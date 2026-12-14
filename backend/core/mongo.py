
from functools import lru_cache

from django.conf import settings
from pymongo import MongoClient
from pymongo.errors import PyMongoError


@lru_cache(maxsize=1)
def get_mongo_client():
    return MongoClient(
        settings.MONGO_URI,
        serverSelectionTimeoutMS=2000,
        connectTimeoutMS=2000,
        maxPoolSize=20,
    )


def get_mongo_database():
    client = get_mongo_client()
    return client[settings.MONGO_DB_NAME]


def check_mongo_connection():
    try:
        client = get_mongo_client()
        client.admin.command("ping")

        return {
            "connected": True,
            "name": settings.MONGO_DB_NAME,
            "message": "MongoDB connection successful",
        }

    except PyMongoError as error:
        return {
            "connected": False,
            "name": settings.MONGO_DB_NAME,
            "message": str(error),
        }
