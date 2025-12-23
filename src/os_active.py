from datetime import datetime, timedelta, timezone
import requests
import logging
import math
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



def extract_workflow_task(s):
    s = s.strip()
    # Match: <workflow_name>_<timestamp>_<number>_<task_name>_<number>_
    match = re.search(
        r'^(.*?)_(\d{8}T\d{6}Z)_\d+_([a-zA-Z0-9_]+?)_\d+_', s
    )
    if match:
        workflow_name = match.group(1)
        task_name = match.group(3)
        return workflow_name, task_name
    return None, None


def prepare_data_for_os(data, querytime, index_name):
    prepared_data = []
    indexes = set()

    for doc in data:
        doc['@timestamp'] = querytime.strftime('%Y-%m-%dT%H:%M:%S.%f') + 'Z'
       
        jobname = doc['jobname']
        res = extract_workflow_task(jobname)
        doc['workflowname'] = res[0]
        doc['taskname'] = res[1]

        corecount = doc['corecount']
        ramcount = doc['minramcount']
        weight = math.ceil(ramcount/0.9/1000/4)
        wegithedCpu = max(corecount, weight)
        doc['wegithedCpu'] = wegithedCpu
        
        _id = str(doc['pandaid']) + '_'+ doc['@timestamp']

        index_to_push = f"{index_name}-{querytime.strftime('%Y-%m')}"
        if index_to_push not in indexes:
            indexes.add(index_to_push)
        prepared_data.append({'_index': index_to_push, '_id': _id, '_source': doc})

    return prepared_data, indexes


def main():
    index_pattern = os.environ.get("INDEX_ACTIVE", "unknown")
    schema = os.environ.get("DB_SCHEMA", "unknown")
    table = os.environ.get("DB_TABLE_ACTIVE", "unknown")

    settings = read_settings()

    os_connection = create_os_connection(settings)
    db_connection = create_db_connection(settings)

    ACCESS = datetime.now(timezone.utc)
    print(f"ACCESS point:{ACCESS}")

    query = f"""
    SELECT pandaid, jeditaskid, reqid, batchid, corecount, minramcount,
           attemptnr, maxattempt, jobstatus, jobname, job_label,
           computingsite, cloud, processingtype, resource_type, produsername,
           creationtime, starttime, modificationtime, statechangetime 
    FROM {schema}.{table}
    WHERE jobstatus='running'
    """

    data = read_query(query, db_connection)

    if len(data) > 0:
        data_for_os, indexes = prepare_data_for_os(data, ACCESS, index_pattern)

        code = create_indicies(os_connection, indexes, "jobs")

        response = send_data_bulk(os_connection, data_for_os)
        print(response)

    print('Completed')

    os_connection.close()
    db_connection.close()


if __name__ == '__main__':
    main()
