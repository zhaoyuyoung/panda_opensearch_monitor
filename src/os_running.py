from datetime import datetime, timedelta, timezone
import requests
import logging
import os, sys
import json, hashlib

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
    
    aggregated = {}
    for item in data:
        site = item['computingsite']
        status = item['jobstatus']
        aggregated.setdefault(site, {})
        aggregated[site].setdefault(status, {'njobs': 0})
        aggregated[site][status]['njobs'] += item['njobs']

    statechecktime = data[0]['ts']
    index_to_push = f"{index_name}-{statechecktime.strftime('%Y-%m')}"
    if index_to_push not in indexes:
        indexes.add(index_to_push)

    common_ts = statechecktime.strftime('%Y-%m-%dT%H:%M:%S') + 'Z'

    for site, statuses in aggregated.items():
        for status, values in statuses.items():
            doc = {
                '@timestamp': common_ts,
                'computingsite': site,
                'njobs': values['njobs'],
                'jobstatus': status,
            }

            hash_string=f"{common_ts}_{site}_{status}"
            _id = hashlib.sha1(hash_string.encode()).hexdigest()

            prepared_data.append({'_index': index_to_push, '_id': _id, '_source': doc})

    return prepared_data, indexes


def main():
    index_pattern = os.environ.get("INDEX_RUNNING", "unknown")
    schema = os.environ.get("DB_SCHEMA", "unknown")
    table = os.environ.get("DB_TABLE_RUNNING", "unknown")

    settings = read_settings()

    os_connection = create_os_connection(settings)
    db_connection = create_db_connection(settings)

    query = f"""
    SELECT ts, computingsite, jobstatus, njobs, resource_type
    FROM {schema}.{table}
    WHERE jobstatus IN ('running', 'activated')
    """

    data = read_query(query, db_connection)

    ACCESS = datetime.now(timezone.utc)
    print(f"ACCESS point:{ACCESS}")

    if len(data) > 0:
        data_for_os, index_os = prepare_data_for_os(data, index_pattern)

        code = create_indicies(os_connection, index_os, "jobs")

        response = send_data_bulk(os_connection, data_for_os)
        print(response)

    print('Completed')

    os_connection.close()
    db_connection.close()


if __name__ == '__main__':
    main()
