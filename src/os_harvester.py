from datetime import datetime, timedelta, timezone
import requests
import logging
import os, sys, re
import json

from utils import (
    read_settings, 
    read_query,
    create_os_connection, 
    create_db_connection,
    create_indicies,
    send_data_bulk
)



def extract_workers(start, end, submit):
    pending = start - submit
    duration = end - start
    pending = pending.seconds + pending.microseconds/1e6
    duration = duration.seconds + duration.microseconds/1e6

    return pending, duration


def prepare_data_for_os(data, querytime, index_name):
    prepared_data = []
    indexes = set()

    for doc in data:
        doc['@timestamp'] = querytime.strftime('%Y-%m-%dT%H:%M:%S.%f') + 'Z'
       
        status = doc['status']
        site = doc['computingsite']
        start = doc['starttime']
        end = doc['endtime']
        submit = doc['submittime']
        if status in ("finished", "failed", "cancelled"):
            res = extract_workers(start, end, submit)
            doc['pendingtime'] = res[0]
            doc['duration'] = res[1]
       
        _id = str(doc['workerid']) + '_' + site
        if status not in ("finished", "failed", "cancelled"):
            _id += '_'+ doc['@timestamp']

        index_to_push = f"{index_name}-{querytime.strftime('%Y-%m')}"
        if index_to_push not in indexes:
            indexes.add(index_to_push)
        prepared_data.append({'_index': index_to_push, '_id': _id, '_source': doc})

    return prepared_data, indexes


def main():
    index_pattern = os.environ.get("INDEX_HARVESTER", "unknown")
    schema = os.environ.get("DB_SCHEMA", "unknown")
    table = os.environ.get("DB_TABLE_HARVESTER", "unknown")

    settings = read_settings()

    os_connection = create_os_connection(settings)
    db_connection = create_db_connection(settings)

    ACCESS = datetime.now(timezone.utc)
    access_str = (ACCESS- timedelta(minutes=10)).strftime('%Y-%m-%d %H:%M:%S')
    submit_str = (ACCESS- timedelta(days=4)).strftime('%Y-%m-%d %H:%M:%S')
    print(f"ACCESS point:{ACCESS}")

    query = f"""
    SELECT * FROM {schema}.{table}
    WHERE (
        (endtime IS NOT NULL AND endtime >= TO_TIMESTAMP('{access_str}', 'YYYY-MM-DD HH24:MI:SS'))
        OR (endtime IS NULL  AND submittime > TO_TIMESTAMP('{submit_str}', 'YYYY-MM-DD HH24:MI:SS'))
      )
    ORDER BY submittime ASC
    """

    data = read_query(query, db_connection)

    if len(data) > 0:
        data_for_os, indexes = prepare_data_for_os(data, ACCESS, index_pattern)

        code = create_indicies(os_connection, indexes, "harvester")

        response = send_data_bulk(os_connection, data_for_os)
        print(response)

    print('Completed')

    os_connection.close()
    db_connection.close()


if __name__ == '__main__':
    main()
