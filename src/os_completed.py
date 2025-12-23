from datetime import datetime, timedelta, timezone
import requests
import logging
import os, sys
import json

from utils import (
    read_settings, 
    read_query,
    create_os_connection, 
    create_db_connection,
    create_indicies,
    send_data_bulk
)


def prepare_data_for_os(data, index_name):
    prepared_data = []
    indexes = set()

    for doc in data:
        statechangetime = doc['statechangetime']
        doc['@timestamp'] = str(statechangetime).replace(' ', 'T') + 'Z'

        _id = doc['pandaid']

        index_to_push = f"{index_name}-{statechangetime.strftime('%Y-%m')}"
        if index_to_push not in indexes:
            indexes.add(index_to_push)
        prepared_data.append({'_index': index_to_push, '_id': _id, '_source': doc})

    return prepared_data, indexes


def get_last_processed_timestamp(os_conn, progress_index):
    try:
        response = os_conn.get(index=progress_index, id="last_processed")
        return response["_source"]["progresstime"]
    except:
        return None


def update_last_processed_timestamp(os_conn, progress_index, timestamp):
    doc = {"progresstime": timestamp}
    os_conn.index(index=progress_index, id="last_processed", body=doc)


def main():
    index_pattern = os.environ.get("INDEX_COMPLETED", "unknown")
    progress_index = os.environ.get("INDEX_PROGRESS", "unknown")
    schema = os.environ.get("DB_SCHEMA", "unknown")
    table = os.environ.get("DB_TABLE_COMPLETED", "unknown")

    settings = read_settings()

    os_connection = create_os_connection(settings)
    db_connection = create_db_connection(settings)

    response = create_indicies(os_connection, {progress_index}, "jobs")
    print(f"create progress-index: {response}")

    ACCESS = get_last_processed_timestamp(os_connection, progress_index)
    if not ACCESS:
        ACCESS = datetime.now(timezone.utc) - timedelta(hours=24)
        ACCESS = ACCESS.strftime('%Y-%m-%d %H:%M:%S')

    print(f"ACCESS point:{ACCESS}")

    query = f"""
    SELECT * FROM {schema}.{table} 
    WHERE statechangetime >= TO_TIMESTAMP('{ACCESS}', 'YYYY-MM-DD HH24:MI:SS')
    ORDER BY statechangetime ASC
    """

    data = read_query(query, db_connection)

    if len(data) > 0:
        data_for_os, indexes = prepare_data_for_os(data, index_pattern)

        code = create_indicies(os_connection, indexes, "jobs")

        response = send_data_bulk(os_connection, data_for_os)

        ACCESS = data[-1]["endtime"]
        update_last_processed_timestamp(os_connection, progress_index, str(ACCESS))

        print(response)

    print('Completed')

    os_connection.close()
    db_connection.close()


if __name__ == '__main__':
    main()
