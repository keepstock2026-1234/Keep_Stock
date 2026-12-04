import os

try:
    import mysql.connector
except Exception:
    mysql = None

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass


def workbench_config():
    return {
        "host": os.getenv("DB_HOST", "127.0.0.1"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER", "root"),
        "password": os.getenv("DB_PASSWORD", "123456"),
        "database": os.getenv("DB_NAME", "Keep_Stock"),
        "autocommit": True,
        "charset": "utf8mb4",
    }


def conectar_workbench():
    if mysql is None:
        raise RuntimeError("mysql-connector-python não instalado. Instale com: pip install mysql-connector-python")
    return mysql.connector.connect(**workbench_config())
