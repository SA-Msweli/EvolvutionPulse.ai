"""Integration tests for localization service

These tests use the real Docker PostgreSQL database to validate localization operations.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

NOTE: This test file relies on fixtures from conftest.py:
- db_session: Provides a fresh AsyncSession with tables created
- test_user: Creates a test user in the database
"""

import pytest
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from sqlalchemy.ext.asyncio import AsyncSession
import pytz

from app.services.localization_service import LocalizationService
from app.services.notification_manager import NotificationManager
from app.schemas.notification import (
    NotificationPreferenceCreate,
    NotificationPreferenceUpdate,
)


@pytest.fixture
async def localization_service(db_session: AsyncSession):
    """Create a localization service instance with real database"""
    return LocalizationService(db_session)


@pytest.fixture
async def notification_manager(db_session: AsyncSession):
    """Create a notification manager instance with real database"""
    return NotificationManager(db_session)


class TestLocalizationService:
    """Test LocalizationService class"""

    async def test_get_user_language_default(self, localization_service, test_user):
        """Test getting user language defaults to English"""
        language = await localization_service.get_user_language(test_user.id)
        assert language == "en"

    async def test_get_user_language_custom(
        self,
        localization_service,
        notification_manager,
        test_user,
    ):
        """Test getting user language returns custom language"""
        # Create preferences with Spanish language
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            language="es",
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Get language
        language = await localization_service.get_user_language(test_user.id)
        assert language == "es"

    async def test_get_user_timezone_default(self, localization_service, test_user):
        """Test getting user timezone defaults to UTC"""
        timezone_str = await localization_service.get_user_timezone(test_user.id)
        assert timezone_str == "UTC"

    async def test_get_user_timezone_custom(
        self,
        localization_service,
        notification_manager,
        test_user,
    ):
        """Test getting user timezone returns custom timezone"""
        # Create preferences with custom timezone
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            timezone="America/New_York",
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Get timezone
        timezone_str = await localization_service.get_user_timezone(test_user.id)
        assert timezone_str == "America/New_York"

    async def test_get_localized_message_english(self, localization_service):
        """Test getting localized message in English"""
        message = localization_service.get_localized_message(
            language="en",
            message_type="task_reminder",
            task_title="Buy groceries",
        )

        assert message["title"] == "Task Reminder"
        assert "Buy groceries" in message["body"]

    async def test_get_localized_message_spanish(self, localization_service):
        """Test getting localized message in Spanish"""
        message = localization_service.get_localized_message(
            language="es",
            message_type="task_reminder",
            task_title="Comprar comestibles",
        )

        assert message["title"] == "Recordatorio de Tarea"
        assert "Comprar comestibles" in message["body"]

    async def test_get_localized_message_french(self, localization_service):
        """Test getting localized message in French"""
        message = localization_service.get_localized_message(
            language="fr",
            message_type="achievement",
            achievement_name="First Goal",
        )

        assert message["title"] == "Succès Débloqué!"
        assert "First Goal" in message["body"]

    async def test_get_localized_message_german(self, localization_service):
        """Test getting localized message in German"""
        message = localization_service.get_localized_message(
            language="de",
            message_type="task_completion",
            task_title="Aufgabe",
        )

        assert message["title"] == "Großartig!"
        assert "Aufgabe" in message["body"]

    async def test_get_localized_message_italian(self, localization_service):
        """Test getting localized message in Italian"""
        message = localization_service.get_localized_message(
            language="it",
            message_type="streak",
            streak_count=7,
        )

        assert message["title"] == "Traguardo di Serie!"
        assert "7" in message["body"]

    async def test_get_localized_message_portuguese(self, localization_service):
        """Test getting localized message in Portuguese"""
        message = localization_service.get_localized_message(
            language="pt",
            message_type="milestone",
            milestone_name="Halfway There",
        )

        assert message["title"] == "Marco Alcançado!"
        assert "Halfway There" in message["body"]

    async def test_get_localized_message_japanese(self, localization_service):
        """Test getting localized message in Japanese"""
        message = localization_service.get_localized_message(
            language="ja",
            message_type="progress_update",
            goal_title="日本語を学ぶ",
            progress_percent=50,
        )

        assert message["title"] == "進捗更新"
        assert "50" in message["body"]

    async def test_get_localized_message_chinese(self, localization_service):
        """Test getting localized message in Chinese"""
        message = localization_service.get_localized_message(
            language="zh",
            message_type="task_reminder",
            task_title="学习中文",
        )

        assert message["title"] == "任务提醒"
        assert "学习中文" in message["body"]

    async def test_get_localized_message_korean(self, localization_service):
        """Test getting localized message in Korean"""
        message = localization_service.get_localized_message(
            language="ko",
            message_type="achievement",
            achievement_name="첫 번째 목표",
        )

        assert message["title"] == "업적 해제!"
        assert "첫 번째 목표" in message["body"]

    async def test_get_localized_message_russian(self, localization_service):
        """Test getting localized message in Russian"""
        message = localization_service.get_localized_message(
            language="ru",
            message_type="task_completion",
            task_title="Задача",
        )

        assert message["title"] == "Отлично!"
        assert "Задача" in message["body"]

    async def test_get_localized_message_unsupported_language(self, localization_service):
        """Test getting localized message with unsupported language defaults to English"""
        message = localization_service.get_localized_message(
            language="xx",  # Invalid language
            message_type="task_reminder",
            task_title="Test",
        )

        # Should default to English
        assert message["title"] == "Task Reminder"
        assert "Test" in message["body"]

    async def test_convert_to_user_timezone(self, localization_service):
        """Test converting UTC datetime to user timezone"""
        # Create a UTC datetime
        utc_dt = datetime(2024, 1, 26, 12, 0, 0, tzinfo=timezone.utc)

        # Convert to New York timezone
        ny_dt = localization_service.convert_to_user_timezone(
            utc_dt,
            "America/New_York",
        )

        # New York is UTC-5 in January, so 12:00 UTC = 07:00 EST
        assert ny_dt.hour == 7
        assert ny_dt.tzinfo.zone == "America/New_York"

    async def test_convert_from_user_timezone(self, localization_service):
        """Test converting datetime from user timezone to UTC"""
        # Create a New York datetime (naive)
        ny_tz = pytz.timezone("America/New_York")
        ny_dt = ny_tz.localize(datetime(2024, 1, 26, 7, 0, 0))

        # Convert to UTC
        utc_dt = localization_service.convert_from_user_timezone(
            ny_dt,
            "America/New_York",
        )

        # Should be 12:00 UTC
        assert utc_dt.hour == 12
        assert utc_dt.tzinfo == timezone.utc

    async def test_get_notification_time_in_user_timezone(
        self,
        localization_service,
        notification_manager,
        test_user,
    ):
        """Test getting notification time in user timezone"""
        # Create preferences with New York timezone
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            timezone="America/New_York",
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Create a UTC datetime
        utc_dt = datetime(2024, 1, 26, 12, 0, 0, tzinfo=timezone.utc)

        # Get time in user timezone
        user_dt = await localization_service.get_notification_time_in_user_timezone(
            test_user.id,
            utc_dt,
        )

        # Should be 07:00 EST
        assert user_dt.hour == 7

    async def test_schedule_notification_for_user_time(
        self,
        localization_service,
        notification_manager,
        test_user,
    ):
        """Test scheduling notification for specific time in user timezone"""
        # Create preferences with New York timezone
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            timezone="America/New_York",
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Schedule for 9:00 AM in New York
        scheduled_utc = await localization_service.schedule_notification_for_user_time(
            test_user.id,
            hour=9,
            minute=0,
            second=0,
        )

        # Convert back to New York to verify
        ny_tz = pytz.timezone("America/New_York")
        scheduled_ny = scheduled_utc.astimezone(ny_tz)

        # Should be 9:00 AM
        assert scheduled_ny.hour == 9
        assert scheduled_ny.minute == 0

    async def test_is_supported_language(self, localization_service):
        """Test checking if language is supported"""
        assert localization_service.is_supported_language("en") is True
        assert localization_service.is_supported_language("es") is True
        assert localization_service.is_supported_language("fr") is True
        assert localization_service.is_supported_language("xx") is False

    async def test_get_supported_languages(self, localization_service):
        """Test getting all supported languages"""
        languages = localization_service.get_supported_languages()

        assert isinstance(languages, dict)
        assert "en" in languages
        assert "es" in languages
        assert "fr" in languages
        assert "de" in languages
        assert "it" in languages
        assert "pt" in languages
        assert "ja" in languages
        assert "zh" in languages
        assert "ko" in languages
        assert "ru" in languages

    async def test_get_supported_timezones(self, localization_service):
        """Test getting all supported timezones"""
        timezones = localization_service.get_supported_timezones()

        assert isinstance(timezones, list)
        assert "UTC" in timezones
        assert "America/New_York" in timezones
        assert "Europe/London" in timezones
        assert "Asia/Tokyo" in timezones

    async def test_validate_language_valid(self, localization_service):
        """Test validating valid language"""
        is_valid = await localization_service.validate_language("en")
        assert is_valid is True

    async def test_validate_language_invalid(self, localization_service):
        """Test validating invalid language"""
        is_valid = await localization_service.validate_language("xx")
        assert is_valid is False

    async def test_validate_timezone_valid(self, localization_service):
        """Test validating valid timezone"""
        is_valid = await localization_service.validate_timezone("America/New_York")
        assert is_valid is True

    async def test_validate_timezone_invalid(self, localization_service):
        """Test validating invalid timezone"""
        is_valid = await localization_service.validate_timezone("Invalid/Timezone")
        assert is_valid is False

    async def test_format_datetime_for_user(
        self,
        localization_service,
        notification_manager,
        test_user,
    ):
        """Test formatting datetime for user timezone"""
        # Create preferences with New York timezone
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            timezone="America/New_York",
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Create a UTC datetime
        utc_dt = datetime(2024, 1, 26, 12, 0, 0, tzinfo=timezone.utc)

        # Format for user
        formatted = await localization_service.format_datetime_for_user(
            test_user.id,
            utc_dt,
            "%Y-%m-%d %H:%M:%S",
        )

        # Should be in New York time (07:00)
        assert "07:00:00" in formatted

    async def test_get_current_time_in_user_timezone(
        self,
        localization_service,
        notification_manager,
        test_user,
    ):
        """Test getting current time in user timezone"""
        # Create preferences with New York timezone
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            timezone="America/New_York",
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Get current time in user timezone
        current_time = await localization_service.get_current_time_in_user_timezone(
            test_user.id
        )

        # Should have New York timezone
        assert current_time.tzinfo.zone == "America/New_York"

    async def test_update_preferences_with_language_validation(
        self,
        notification_manager,
        test_user,
    ):
        """Test updating preferences validates language"""
        # Create initial preferences
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            language="en",
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Update with valid language
        update_data = NotificationPreferenceUpdate(language="es")
        updated = await notification_manager.updatePreferences(test_user.id, update_data)
        assert updated.language == "es"

        # Try to update with invalid language
        invalid_update = NotificationPreferenceUpdate(language="xx")
        with pytest.raises(ValueError, match="Unsupported language"):
            await notification_manager.updatePreferences(test_user.id, invalid_update)

    async def test_update_preferences_with_timezone_validation(
        self,
        notification_manager,
        test_user,
    ):
        """Test updating preferences validates timezone"""
        # Create initial preferences
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            timezone="UTC",
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Update with valid timezone
        update_data = NotificationPreferenceUpdate(timezone="America/New_York")
        updated = await notification_manager.updatePreferences(test_user.id, update_data)
        assert updated.timezone == "America/New_York"

        # Try to update with invalid timezone
        invalid_update = NotificationPreferenceUpdate(timezone="Invalid/Timezone")
        with pytest.raises(ValueError, match="Invalid timezone"):
            await notification_manager.updatePreferences(test_user.id, invalid_update)

    async def test_create_preferences_with_language_validation(
        self,
        notification_manager,
        test_user,
    ):
        """Test creating preferences validates language"""
        # Create with valid language
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            language="fr",
        )
        prefs = await notification_manager.createPreferences(test_user.id, pref_data)
        assert prefs.language == "fr"

    async def test_create_preferences_with_invalid_language(
        self,
        notification_manager,
        test_user,
    ):
        """Test creating preferences with invalid language raises error"""
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            language="xx",
        )

        with pytest.raises(ValueError, match="Unsupported language"):
            await notification_manager.createPreferences(test_user.id, pref_data)

    async def test_create_preferences_with_timezone_validation(
        self,
        notification_manager,
        test_user,
    ):
        """Test creating preferences validates timezone"""
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            timezone="Europe/London",
        )
        prefs = await notification_manager.createPreferences(test_user.id, pref_data)
        assert prefs.timezone == "Europe/London"

    async def test_create_preferences_with_invalid_timezone(
        self,
        notification_manager,
        test_user,
    ):
        """Test creating preferences with invalid timezone raises error"""
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            timezone="Invalid/Timezone",
        )

        with pytest.raises(ValueError, match="Invalid timezone"):
            await notification_manager.createPreferences(test_user.id, pref_data)
