
from datetime import datetime, timezone

from rest_framework.decorators import api_view
from rest_framework.response import Response

from .mongo import check_mongo_connection


@api_view(["GET"])
def health_check(request):
    mongo_status = check_mongo_connection()

    return Response({
        "status": "ok",
        "application": "LIFEY",

        "backend": {
            "status": "online",
            "framework": "Django REST Framework",
        },

        "database": {
            "status": (
                "connected"
                if mongo_status["connected"]
                else "disconnected"
            ),
            "name": mongo_status["name"],
            "message": mongo_status["message"],
        },

        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),
    })
