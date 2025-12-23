from datetime import datetime, timedelta
from opensearchpy import OpenSearch, helpers
import psycopg2

import copy
import json, hashlib
import logging
import os, sys, re


PROJECT_PATH = os.path.abspath(os.path.dirname(__file__))
OS_MAPPING_FILE = PROJECT_PATH + '/mapping.json'
SETTINGS_FILE = "settings.json"
FULL_SETTINGS_PATH = PROJECT_PATH + '/' + SETTINGS_FILE


class DateTimeEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, datetime):
            return o.isoformat()

        return json.JSONEncoder.default(self, o)


def read_query(query, connection):
    cursor = connection.cursor()
    try:
        cursor.execute(query)
        return rows_to_dict_list(cursor)
    finally:
        if cursor is not None:
            cursor.close()


def rows_to_dict_list(cursor):
    columns = [str(i[0]).lower() for i in cursor.description]
    return [dict(zip(columns, row)) for row in cursor]


def send_data_bulk(os_connection, data):
    try:
        return helpers.bulk(os_connection, data, chunk_size=1000)
    except Exception as ex:
        print(ex)


def read_settings():
    with open(FULL_SETTINGS_PATH) as f:
        settings = json.load(f)
    return settings


def create_os_connection(settings):
    if 'os_connection' in settings:
        os_settings = settings['os_connection']
        os_conn = OpenSearch(
            hosts = [os_settings['oshost']],
            http_auth=(os_settings['oslogin'], os_settings['ospassword']),
            use_ssl = True,
            verify_certs = True,
        )
        return os_conn
    else:
        raise Exception


def create_db_connection(settings):
    if 'db_connection' in settings:
        db_settings = settings['db_connection']
        try:
            return psycopg2.connect(
                dbname = db_settings['dbname'],
                host = db_settings['host'],
                user = db_settings['dbuser'],
                password = db_settings['dbpasswd'],
                port = db_settings['port']
            )

        except Exception as ex:
            print(ex)
    else:
        raise Exception
    


def create_indicies(os_conn, index_list, index_opt):
    with open(OS_MAPPING_FILE, "r", encoding="utf-8") as file:
        all_defs = json.loads(file.read())
    
    common_def = all_defs["common"]
    index_def = copy.deepcopy(common_def)
    mapping = index_def["mappings"]["properties"].update(all_defs[index_opt]["properties"])
    
    for index_name in index_list:
        try:
            if not os_conn.indices.exists(index=index_name):
                print(f"*********Creating index: {index_name}")
                os_conn.indices.create(index=index_name, body=mapping)
                print(f"Index created")
            else:
                print(f"Index '{index_name}' already exists.")
        except Exception as ex:
            print(ex)

    return '200'
