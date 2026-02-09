"""Localization service for notifications

Handles multi-language support and timezone-aware notifications.
"""

from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any
from uuid import UUID
import pytz
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.notification_preference_repository import NotificationPreferenceRepository
from app.utils.logger import Logger

logger = Logger(__name__)


# Supported languages and their translations
SUPPORTED_LANGUAGES = {
    "en": "English",
    "es": "Español",
    "fr": "Français",
    "de": "Deutsch",
    "it": "Italiano",
    "pt": "Português",
    "ja": "日本語",
    "zh": "中文",
    "ko": "한국어",
    "ru": "Русский",
}

# Notification message templates by language
NOTIFICATION_TEMPLATES = {
    "en": {
        "task_reminder": {
            "title": "Task Reminder",
            "body": "You have a task due: {task_title}",
        },
        "task_completion": {
            "title": "Great Job!",
            "body": "You completed: {task_title}",
        },
        "achievement": {
            "title": "Achievement Unlocked!",
            "body": "You've achieved: {achievement_name}",
        },
        "streak": {
            "title": "Streak Milestone!",
            "body": "You have a {streak_count}-day streak!",
        },
        "milestone": {
            "title": "Milestone Reached!",
            "body": "You've reached a milestone: {milestone_name}",
        },
        "progress_update": {
            "title": "Progress Update",
            "body": "You're {progress_percent}% complete with {goal_title}",
        },
    },
    "es": {
        "task_reminder": {
            "title": "Recordatorio de Tarea",
            "body": "Tienes una tarea vencida: {task_title}",
        },
        "task_completion": {
            "title": "¡Excelente!",
            "body": "Completaste: {task_title}",
        },
        "achievement": {
            "title": "¡Logro Desbloqueado!",
            "body": "Has logrado: {achievement_name}",
        },
        "streak": {
            "title": "¡Hito de Racha!",
            "body": "¡Tienes una racha de {streak_count} días!",
        },
        "milestone": {
            "title": "¡Hito Alcanzado!",
            "body": "Has alcanzado un hito: {milestone_name}",
        },
        "progress_update": {
            "title": "Actualización de Progreso",
            "body": "Estás {progress_percent}% completo con {goal_title}",
        },
    },
    "fr": {
        "task_reminder": {
            "title": "Rappel de Tâche",
            "body": "Vous avez une tâche à faire: {task_title}",
        },
        "task_completion": {
            "title": "Excellent!",
            "body": "Vous avez complété: {task_title}",
        },
        "achievement": {
            "title": "Succès Débloqué!",
            "body": "Vous avez réalisé: {achievement_name}",
        },
        "streak": {
            "title": "Jalon de Série!",
            "body": "Vous avez une série de {streak_count} jours!",
        },
        "milestone": {
            "title": "Jalon Atteint!",
            "body": "Vous avez atteint un jalon: {milestone_name}",
        },
        "progress_update": {
            "title": "Mise à Jour de Progression",
            "body": "Vous êtes {progress_percent}% complété avec {goal_title}",
        },
    },
    "de": {
        "task_reminder": {
            "title": "Aufgabenerinnerung",
            "body": "Sie haben eine fällige Aufgabe: {task_title}",
        },
        "task_completion": {
            "title": "Großartig!",
            "body": "Sie haben abgeschlossen: {task_title}",
        },
        "achievement": {
            "title": "Erfolg Freigeschaltet!",
            "body": "Sie haben erreicht: {achievement_name}",
        },
        "streak": {
            "title": "Streak-Meilenstein!",
            "body": "Sie haben eine {streak_count}-Tage-Serie!",
        },
        "milestone": {
            "title": "Meilenstein Erreicht!",
            "body": "Sie haben einen Meilenstein erreicht: {milestone_name}",
        },
        "progress_update": {
            "title": "Fortschrittsupdate",
            "body": "Sie sind {progress_percent}% fertig mit {goal_title}",
        },
    },
    "it": {
        "task_reminder": {
            "title": "Promemoria Attività",
            "body": "Hai un'attività scaduta: {task_title}",
        },
        "task_completion": {
            "title": "Ottimo Lavoro!",
            "body": "Hai completato: {task_title}",
        },
        "achievement": {
            "title": "Risultato Sbloccato!",
            "body": "Hai raggiunto: {achievement_name}",
        },
        "streak": {
            "title": "Traguardo di Serie!",
            "body": "Hai una serie di {streak_count} giorni!",
        },
        "milestone": {
            "title": "Traguardo Raggiunto!",
            "body": "Hai raggiunto un traguardo: {milestone_name}",
        },
        "progress_update": {
            "title": "Aggiornamento Progresso",
            "body": "Sei {progress_percent}% completo con {goal_title}",
        },
    },
    "pt": {
        "task_reminder": {
            "title": "Lembrete de Tarefa",
            "body": "Você tem uma tarefa vencida: {task_title}",
        },
        "task_completion": {
            "title": "Ótimo Trabalho!",
            "body": "Você completou: {task_title}",
        },
        "achievement": {
            "title": "Conquista Desbloqueada!",
            "body": "Você conquistou: {achievement_name}",
        },
        "streak": {
            "title": "Marco de Sequência!",
            "body": "Você tem uma sequência de {streak_count} dias!",
        },
        "milestone": {
            "title": "Marco Alcançado!",
            "body": "Você alcançou um marco: {milestone_name}",
        },
        "progress_update": {
            "title": "Atualização de Progresso",
            "body": "Você está {progress_percent}% completo com {goal_title}",
        },
    },
    "ja": {
        "task_reminder": {
            "title": "タスクリマインダー",
            "body": "期限切れのタスクがあります: {task_title}",
        },
        "task_completion": {
            "title": "素晴らしい!",
            "body": "完了しました: {task_title}",
        },
        "achievement": {
            "title": "アチーブメント解除!",
            "body": "達成しました: {achievement_name}",
        },
        "streak": {
            "title": "ストリークマイルストーン!",
            "body": "{streak_count}日間のストリークがあります!",
        },
        "milestone": {
            "title": "マイルストーン達成!",
            "body": "マイルストーンに達しました: {milestone_name}",
        },
        "progress_update": {
            "title": "進捗更新",
            "body": "{goal_title}は{progress_percent}%完了しています",
        },
    },
    "zh": {
        "task_reminder": {
            "title": "任务提醒",
            "body": "您有一个逾期任务: {task_title}",
        },
        "task_completion": {
            "title": "做得好!",
            "body": "您已完成: {task_title}",
        },
        "achievement": {
            "title": "成就解锁!",
            "body": "您已达成: {achievement_name}",
        },
        "streak": {
            "title": "连胜里程碑!",
            "body": "您有{streak_count}天的连胜!",
        },
        "milestone": {
            "title": "里程碑达成!",
            "body": "您已达到里程碑: {milestone_name}",
        },
        "progress_update": {
            "title": "进度更新",
            "body": "您在{goal_title}上已完成{progress_percent}%",
        },
    },
    "ko": {
        "task_reminder": {
            "title": "작업 알림",
            "body": "기한이 지난 작업이 있습니다: {task_title}",
        },
        "task_completion": {
            "title": "잘했어요!",
            "body": "완료했습니다: {task_title}",
        },
        "achievement": {
            "title": "업적 해제!",
            "body": "달성했습니다: {achievement_name}",
        },
        "streak": {
            "title": "연속 달성!",
            "body": "{streak_count}일 연속 달성!",
        },
        "milestone": {
            "title": "마일스톤 달성!",
            "body": "마일스톤을 달성했습니다: {milestone_name}",
        },
        "progress_update": {
            "title": "진행 상황 업데이트",
            "body": "{goal_title}에서 {progress_percent}% 완료했습니다",
        },
    },
    "ru": {
        "task_reminder": {
            "title": "Напоминание о задаче",
            "body": "У вас есть просроченная задача: {task_title}",
        },
        "task_completion": {
            "title": "Отлично!",
            "body": "Вы завершили: {task_title}",
        },
        "achievement": {
            "title": "Достижение разблокировано!",
            "body": "Вы достигли: {achievement_name}",
        },
        "streak": {
            "title": "Вехи серии!",
            "body": "У вас есть серия из {streak_count} дней!",
        },
        "milestone": {
            "title": "Веха достигнута!",
            "body": "Вы достигли вехи: {milestone_name}",
        },
        "progress_update": {
            "title": "Обновление прогресса",
            "body": "Вы на {progress_percent}% завершили {goal_title}",
        },
    },
}


class LocalizationService:
    """Service for handling notification localization and timezone-aware scheduling"""

    def __init__(self, db: AsyncSession):
        """Initialize localization service with database session"""
        self.db = db
        self.preference_repo = NotificationPreferenceRepository(db)

    async def get_user_language(self, user_id: UUID) -> str:
        """
        Get user's preferred language.

        Returns:
        - Language code (e.g., 'en', 'es', 'fr')
        - Defaults to 'en' if not set

        Requirements: 10.1, 10.2, 10.3, 10.4, 10.5
        """
        try:
            preferences = await self.preference_repo.get_preference_by_user_id(user_id)
            if preferences and preferences.language:
                # Validate language is supported
                if preferences.language in SUPPORTED_LANGUAGES:
                    return preferences.language
            return "en"  # Default to English
        except Exception as e:
            logger.warning(
                f"Failed to get user language, defaulting to English",
                error=e,
                metadata={"user_id": str(user_id)},
            )
            return "en"

    async def get_user_timezone(self, user_id: UUID) -> str:
        """
        Get user's timezone.

        Returns:
        - Timezone string (e.g., 'America/New_York', 'Europe/London')
        - Defaults to 'UTC' if not set

        Requirements: 10.1, 10.2, 10.3, 10.4, 10.5
        """
        try:
            preferences = await self.preference_repo.get_preference_by_user_id(user_id)
            if preferences and preferences.timezone:
                # Validate timezone is valid
                try:
                    pytz.timezone(preferences.timezone)
                    return preferences.timezone
                except pytz.exceptions.UnknownTimeZoneError:
                    logger.warning(
                        f"Invalid timezone, defaulting to UTC",
                        metadata={"user_id": str(user_id), "timezone": preferences.timezone},
                    )
                    return "UTC"
            return "UTC"  # Default to UTC
        except Exception as e:
            logger.warning(
                f"Failed to get user timezone, defaulting to UTC",
                error=e,
                metadata={"user_id": str(user_id)},
            )
            return "UTC"

    def get_localized_message(
        self,
        language: str,
        message_type: str,
        **kwargs,
    ) -> Dict[str, str]:
        """
        Get localized notification message.

        Args:
        - language: Language code (e.g., 'en', 'es')
        - message_type: Type of message (e.g., 'task_reminder', 'achievement')
        - **kwargs: Variables to substitute in the message template

        Returns:
        - Dictionary with 'title' and 'body' keys

        Requirements: 10.1, 10.2, 10.3, 10.4, 10.5
        """
        # Default to English if language not supported
        if language not in SUPPORTED_LANGUAGES:
            language = "en"

        # Get template for language and message type
        templates = NOTIFICATION_TEMPLATES.get(language, NOTIFICATION_TEMPLATES["en"])
        template = templates.get(message_type, templates.get("task_reminder"))

        try:
            # Format template with provided variables
            title = template["title"]
            body = template["body"].format(**kwargs)

            return {
                "title": title,
                "body": body,
            }
        except KeyError as e:
            logger.warning(
                f"Missing template variable",
                error=e,
                metadata={
                    "language": language,
                    "message_type": message_type,
                    "variables": list(kwargs.keys()),
                },
            )
            # Return unformatted template
            return {
                "title": template["title"],
                "body": template["body"],
            }

    def convert_to_user_timezone(
        self,
        dt: datetime,
        user_timezone: str,
    ) -> datetime:
        """
        Convert UTC datetime to user's timezone.

        Args:
        - dt: Datetime in UTC
        - user_timezone: User's timezone string

        Returns:
        - Datetime in user's timezone

        Requirements: 10.1, 10.2, 10.3, 10.4, 10.5
        """
        try:
            # Ensure dt is timezone-aware (UTC)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)

            # Convert to user's timezone
            tz = pytz.timezone(user_timezone)
            return dt.astimezone(tz)
        except Exception as e:
            logger.warning(
                f"Failed to convert timezone, returning original datetime",
                error=e,
                metadata={"timezone": user_timezone},
            )
            return dt

    def convert_from_user_timezone(
        self,
        dt: datetime,
        user_timezone: str,
    ) -> datetime:
        """
        Convert datetime from user's timezone to UTC.

        Args:
        - dt: Datetime in user's timezone
        - user_timezone: User's timezone string

        Returns:
        - Datetime in UTC

        Requirements: 10.1, 10.2, 10.3, 10.4, 10.5
        """
        try:
            # If dt is naive, assume it's in user's timezone
            if dt.tzinfo is None:
                tz = pytz.timezone(user_timezone)
                dt = tz.localize(dt)

            # Convert to UTC
            return dt.astimezone(timezone.utc)
        except Exception as e:
            logger.warning(
                f"Failed to convert from user timezone, returning original datetime",
                error=e,
                metadata={"timezone": user_timezone},
            )
            return dt

    async def get_notification_time_in_user_timezone(
        self,
        user_id: UUID,
        notification_time: datetime,
    ) -> datetime:
        """
        Get notification time in user's timezone.

        Args:
        - user_id: User ID
        - notification_time: Notification time in UTC

        Returns:
        - Notification time in user's timezone

        Requirements: 10.1, 10.2, 10.3, 10.4, 10.5
        """
        user_timezone = await self.get_user_timezone(user_id)
        return self.convert_to_user_timezone(notification_time, user_timezone)

    async def schedule_notification_for_user_time(
        self,
        user_id: UUID,
        hour: int,
        minute: int,
        second: int = 0,
    ) -> datetime:
        """
        Schedule a notification for a specific time in user's timezone.

        Args:
        - user_id: User ID
        - hour: Hour (0-23)
        - minute: Minute (0-59)
        - second: Second (0-59)

        Returns:
        - Scheduled time in UTC

        Requirements: 10.1, 10.2, 10.3, 10.4, 10.5
        """
        user_timezone = await self.get_user_timezone(user_id)

        try:
            # Get current time in user's timezone
            tz = pytz.timezone(user_timezone)
            now_utc = datetime.now(timezone.utc)
            now_user_tz = now_utc.astimezone(tz)

            # Create target time in user's timezone
            target_time = now_user_tz.replace(
                hour=hour,
                minute=minute,
                second=second,
                microsecond=0,
            )

            # If target time is in the past, schedule for tomorrow
            if target_time <= now_user_tz:
                target_time = target_time + timedelta(days=1)

            # Convert back to UTC
            return target_time.astimezone(timezone.utc)
        except Exception as e:
            logger.warning(
                f"Failed to schedule notification for user time",
                error=e,
                metadata={"user_id": str(user_id), "hour": hour, "minute": minute},
            )
            # Fallback: schedule for 1 hour from now
            return datetime.now(timezone.utc) + timedelta(hours=1)

    def is_supported_language(self, language: str) -> bool:
        """
        Check if language is supported.

        Args:
        - language: Language code

        Returns:
        - True if supported, False otherwise

        Requirements: 10.4
        """
        return language in SUPPORTED_LANGUAGES

    def get_supported_languages(self) -> Dict[str, str]:
        """
        Get all supported languages.

        Returns:
        - Dictionary mapping language codes to language names

        Requirements: 10.4
        """
        return SUPPORTED_LANGUAGES.copy()

    def get_supported_timezones(self) -> list[str]:
        """
        Get all supported timezones.

        Returns:
        - List of timezone strings

        Requirements: 10.5
        """
        return pytz.all_timezones

    async def validate_language(self, language: str) -> bool:
        """
        Validate if language is supported.

        Args:
        - language: Language code

        Returns:
        - True if valid, False otherwise

        Requirements: 10.1, 10.2, 10.3, 10.4, 10.5
        """
        return self.is_supported_language(language)

    async def validate_timezone(self, timezone_str: str) -> bool:
        """
        Validate if timezone is valid.

        Args:
        - timezone_str: Timezone string

        Returns:
        - True if valid, False otherwise

        Requirements: 10.1, 10.2, 10.3, 10.4, 10.5
        """
        try:
            pytz.timezone(timezone_str)
            return True
        except pytz.exceptions.UnknownTimeZoneError:
            return False

    async def format_datetime_for_user(
        self,
        user_id: UUID,
        dt: datetime,
        format_str: str = "%Y-%m-%d %H:%M:%S",
    ) -> str:
        """
        Format datetime for user's timezone and locale.

        Args:
        - user_id: User ID
        - dt: Datetime to format (in UTC)
        - format_str: Format string

        Returns:
        - Formatted datetime string

        Requirements: 10.1, 10.2, 10.3, 10.4, 10.5
        """
        user_timezone = await self.get_user_timezone(user_id)
        user_dt = self.convert_to_user_timezone(dt, user_timezone)
        return user_dt.strftime(format_str)

    async def get_current_time_in_user_timezone(self, user_id: UUID) -> datetime:
        """
        Get current time in user's timezone.

        Args:
        - user_id: User ID

        Returns:
        - Current time in user's timezone

        Requirements: 10.1, 10.2, 10.3, 10.4, 10.5
        """
        user_timezone = await self.get_user_timezone(user_id)
        now_utc = datetime.now(timezone.utc)
        return self.convert_to_user_timezone(now_utc, user_timezone)
