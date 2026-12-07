"""互換用の試合処理APIを再公開する。

新しいコードは match_factory、local_match、online_session を直接利用する。
"""
from smash_demo.client.app.local_match import step_local_match
from smash_demo.client.app.match_factory import create_match_entities
from smash_demo.client.app.online_session import (
    cycle_lobby_role,
    leave_online_session,
    start_lobby_match,
    start_online_session,
    step_online_session,
    submit_online_team,
)
