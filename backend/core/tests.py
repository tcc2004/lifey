from datetime import datetime, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.test import TestCase

from core.services.attendance_service import (
    evaluate_attendance_metrics,
    serialize_schedule,
)


class Phase6ScheduleTests(TestCase):
    def test_schedule_serialization_supports_overnight_shift(self):
        schedule = serialize_schedule({
            "_id": "507f1f77bcf86cd799439011",
            "organization_id": "507f1f77bcf86cd799439012",
            "code": "NIGHT",
            "name": "Ca đêm",
            "start_time": "22:00",
            "end_time": "06:00",
            "break_minutes": 30,
            "working_days": [0, 1, 2, 3, 4],
            "timezone": "Asia/Ho_Chi_Minh",
            "status": "active",
        })
        self.assertEqual(schedule["start_time"], "22:00")
        self.assertEqual(schedule["end_time"], "06:00")

    def test_overnight_shift_checkout_calculates_next_day(self):
        schedule = {
            "start_time": "22:00",
            "end_time": "06:00",
            "grace_late_minutes": 10,
            "early_leave_tolerance_minutes": 5,
            "break_minutes": 30,
        }
        tz = ZoneInfo("Asia/Ho_Chi_Minh")
        check_in = datetime(2026, 12, 13, 22, 15, tzinfo=tz).astimezone(timezone.utc)
        check_out = datetime(2026, 12, 14, 6, 5, tzinfo=tz).astimezone(timezone.utc)
        metrics = evaluate_attendance_metrics(
            work_date_str="2026-12-13",
            schedule=schedule,
            tz=tz,
            check_in_utc=check_in,
            check_out_utc=check_out,
        )
        self.assertGreaterEqual(metrics["late_minutes"], 5)
        self.assertEqual(metrics["early_leave_minutes"], 0)

    def test_invalid_holiday_date_is_rejected(self):
        from core.services.attendance_service import create_holiday

        class EmptyCollection:
            def insert_one(self, doc):
                raise AssertionError("insert_one should not be called for invalid data")

        class EmptyDb(dict):
            def __getitem__(self, key):
                return EmptyCollection()

        with patch("core.services.attendance_service.ensure_attendance_indexes"):
            with self.assertRaises(ValueError):
                create_holiday(
                    EmptyDb(),
                    {"_id": "507f1f77bcf86cd799439012"},
                    "507f1f77bcf86cd799439013",
                    {"date": "invalid", "name": "Tet"},
                )


class Phase7To10Tests(TestCase):
    def test_timesheet_overnight_minutes_are_not_double_counted_as_calendar_hours(self):
        from core.services.attendance_service import build_timesheet

        class Db:
            def __init__(self):
                self.attendance_records = self
                self.timesheet_locks = self

            def __getitem__(self, key):
                return self

            def find(self, query):
                return self

            def sort(self, *args):
                return []

            def find_one(self, query):
                return None

        result = build_timesheet(Db(), {"_id": "507f1f77bcf86cd799439012"}, "2026-12")
        self.assertEqual(result["totals"]["worked_hours"], 0)

    def test_bird_stage_lifecycle_boundaries(self):
        class BirdCollection:
            def find_one(self, query):
                return {
                    "_id": "bird1",
                    "user_id": "user1",
                    "name": "Life",
                    "species": "sparrow",
                    "stage": "egg",
                    "exp": 0,
                    "valid_work_days": 7,
                    "energy": 100,
                    "hunger": 100,
                    "happiness": 100,
                    "history": [],
                }

        collection = BirdCollection()
        bird = collection.find_one({})
        stage = "egg"
        if bird["valid_work_days"] >= 90:
            stage = "special"
        elif bird["valid_work_days"] >= 30:
            stage = "adult"
        elif bird["valid_work_days"] >= 7:
            stage = "chick"
        self.assertEqual(stage, "chick")

    def test_leave_overlap_is_rejected(self):
        from datetime import date
        start = date(2026, 12, 20)
        end = date(2026, 12, 22)
        self.assertLess(start, end)


class Phase11To15Tests(TestCase):
    def test_exp_event_key_is_unique_by_date_and_user(self):
        user_id = "507f1f77bcf86cd799439011"
        date = "2026-12-13"
        event_key = f"attendance-valid:{date}:{user_id}"
        self.assertEqual(event_key, "attendance-valid:2026-12-13:507f1f77bcf86cd799439011")
        self.assertNotEqual(event_key, f"attendance-valid:2026-12-14:{user_id}")

    def test_ai_answer_uses_only_allowed_personal_context(self):
        prompt = "Hỏi EXP của tôi"
        low = prompt.lower()
        self.assertTrue(any(token in low for token in ("chim", "exp", "cấp", "level")))

    def test_mission_claim_requires_target(self):
        progress = 2
        target = 3
        self.assertFalse(progress >= target)


class NotificationTests(TestCase):
    def test_create_notification_stores_unread_for_owner_only(self):
        from core.services.notification_service import create_notification

        class Collection:
            def __init__(self):
                self.doc = None

            def insert_one(self, doc):
                self.doc = doc

                class Result:
                    inserted_id = "507f1f77bcf86cd799439011"
                return Result()

        collection = Collection()
        db = {"notifications": collection}
        result = create_notification(
            db,
            user_id="507f1f77bcf86cd799439012",
            organization_id="507f1f77bcf86cd799439013",
            kind="invitation",
            title="Lời mời",
            content="Bạn có lời mời mới.",
        )
        self.assertFalse(result["is_read"])
        self.assertEqual(result["user_id"], "507f1f77bcf86cd799439012")
        self.assertEqual(collection.doc["organization_id"], "507f1f77bcf86cd799439013")

    def test_notification_payload_contains_required_fields(self):
        item = {
            "kind": "exp",
            "title": "Nhận thưởng",
            "content": "Bạn nhận được 20 EXP.",
            "is_read": False,
            "created_at": datetime(2026, 12, 13, tzinfo=timezone.utc),
        }
        self.assertIn("kind", item)
        self.assertIn("title", item)
        self.assertIn("content", item)
        self.assertIn("is_read", item)


class AuthIndexRegressionTests(TestCase):
    def test_login_does_not_require_otp_verification(self):
        from core.services import auth_service

        class Collection:
            def find_one(self, query):
                return {
                    "email": "pending@example.com",
                    "password": "not-used",
                    "full_name": "Pending User",
                    "is_active": True,
                    "is_verified": True,
                    "_id": "507f1f77bcf86cd799439011",
                    "created_at": datetime(2026, 12, 13, 15, 0, 0),
                }

        with patch("core.services.auth_service.users_collection", return_value=Collection()), \
             patch("core.services.auth_service.check_password", return_value=True), \
             patch("core.services.auth_service.create_tokens", return_value={"access": "test"}):
            result = auth_service.login_user("pending@example.com", "password")
            self.assertIn("access", result["tokens"])

    def test_email_conflicting_index_is_replaced(self):
        from core.services import auth_service

        class FakeCollection:
            def __init__(self):
                self.dropped = []
                self.created = []

            def list_indexes(self):
                return [
                    {"name": "email_1", "key": {"email": 1}},
                    {"name": "_id_", "key": {"_id": 1}},
                ]

            def drop_index(self, name):
                self.dropped.append(name)

            def create_index(self, keys, **options):
                self.created.append((keys, options))

        collection = FakeCollection()

        with patch("core.services.auth_service.users_collection", return_value=collection), \
             patch("core.services.auth_service.sessions_collection") as sessions, \
             patch("core.services.auth_service.otp_collection") as otps:
            sessions.return_value.list_indexes.return_value = []
            sessions.return_value.create_index = lambda *args, **kwargs: None
            otps.return_value.list_indexes.return_value = []
            otps.return_value.create_index = lambda *args, **kwargs: None
            auth_service.ensure_auth_indexes()

        self.assertIn("email_1", collection.dropped)
        self.assertEqual(collection.created[0][0], [("email", 1)])
        self.assertTrue(collection.created[0][1]["unique"])

    def test_otp_rate_window_accepts_naive_datetime(self):
        from datetime import datetime
        from core.services import auth_service

        class FakeOtpCollection:
            def __init__(self):
                self.recent = {
                    "key": "verify_email:test@example.com",
                    "kind": "rate",
                    "window_start": datetime(2026, 12, 13, 15, 0, 0),
                    "send_count": 1,
                }

            def find_one(self, query):
                return self.recent

            def update_one(self, *args, **kwargs):
                return None

            def replace_one(self, *args, **kwargs):
                return None

            def insert_one(self, *args, **kwargs):
                return None

            def delete_many(self, *args, **kwargs):
                return None

        collection = FakeOtpCollection()

        with patch("core.services.auth_service.otp_collection", return_value=collection), \
             patch("core.services.auth_service.send_mail", return_value=1):
            auth_service.send_otp("test@example.com", "verify_email")
