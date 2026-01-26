"""Session repository - To be implemented in Task 3"""

# This file will be implemented in Task 3: Implement authentication service
# It will contain the SessionRepository class with methods:
# - create_session(user_id: UUID, token_hash: str, ip_address: str, user_agent: str) -> Session
# - get_session_by_token_hash(token_hash: str) -> Session | None
# - get_session_by_user_id(user_id: UUID) -> list[Session]
# - update_last_activity(session_id: UUID) -> bool
# - delete_session(session_id: UUID) -> bool
# - delete_expired_sessions() -> int
