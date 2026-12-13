from fastapi.testclient import TestClient
from app.main import app


def test_daily_checkin_claim_is_idempotent_and_credits_coins():
    client = TestClient(app)
    import time
    headers = {'X-Telegram-Init-Data': f'{{"id":{991238881 + int(time.time())},"username":"daily_claim"}}'}
    bootstrap = client.get('/api/bootstrap', headers=headers)
    assert bootstrap.status_code == 200
    before = bootstrap.json()['profile']['coins']
    tasks = client.get('/api/tasks', headers=headers)
    assert tasks.status_code == 200
    login = next(x for x in tasks.json()['tasks'] if x['code'] == 'daily_login')
    assert login['completed'] is True
    claim = client.post('/api/tasks/daily_login/claim', headers=headers)
    assert claim.status_code == 200
    assert claim.json()['coins'] == before + login['reward']
    duplicate = client.post('/api/tasks/daily_login/claim', headers=headers)
    assert duplicate.status_code == 409


def test_leaderboard_is_available_and_ranked():
    client = TestClient(app)
    import time
    headers = {'X-Telegram-Init-Data': f'{{"id":{991238882 + int(time.time())},"username":"leader_test"}}'}
    assert client.get('/api/bootstrap', headers=headers).status_code == 200
    result = client.get('/api/leaderboard')
    assert result.status_code == 200
    assert result.json()[0]['rank'] == 1


def test_new_player_gets_starter_car_and_catalog_has_individual_artwork():
    import time
    client = TestClient(app)
    headers = {'X-Telegram-Init-Data': f'{{"id":{991238883 + int(time.time())},"username":"new_fleet"}}'}
    response = client.get('/api/bootstrap', headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data['cities']) == 15
    assert len(data['catalog']) == 25
    assert data['vehicles'][0]['catalog']['model'] == 'Toyota Prius 2012'
    image_paths = [x['image_url'] for x in data['catalog']]
    assert len(set(image_paths)) == 25
    assert all(path.startswith('/cars/') and path.endswith('.webp') for path in image_paths)


def test_referral_bonus_requires_ten_genuine_completed_rides():
    import time
    from datetime import datetime, timezone, timedelta
    from app.db import SessionLocal
    from app.models import User, PlayerVehicle

    client = TestClient(app)
    stamp = int(time.time())
    inviter_headers = {'X-Telegram-Init-Data': f'{{"id":{991238900 + stamp},"username":"inviter"}}'}
    assert client.get('/api/bootstrap', headers=inviter_headers).status_code == 200
    inviter_ref = client.get('/api/referrals', headers=inviter_headers).json()
    inviter_before = client.get('/api/bootstrap', headers=inviter_headers).json()['profile']['coins']

    invitee_headers = {
        'X-Telegram-Init-Data': f'{{"id":{991238901 + stamp},"username":"invitee"}}',
        'X-Referral-Code': inviter_ref['code'],
    }
    assert client.get('/api/bootstrap', headers=invitee_headers).status_code == 200
    assert client.get('/api/referrals', headers=inviter_headers).json()['invited'] == 1

    db = SessionLocal()
    try:
        invitee = db.query(User).filter_by(telegram_id=991238901 + stamp).one()
        vehicle = db.query(PlayerVehicle).filter_by(user_id=invitee.id).one()
        vehicle.total_orders = 10
        vehicle.last_order_at = datetime.now(timezone.utc) - timedelta(hours=24)
        db.commit()
    finally:
        db.close()

    collected = client.post('/api/income/collect', headers=invitee_headers)
    assert collected.status_code == 200 and collected.json()['completed'] > 0
    stats = client.get('/api/referrals', headers=inviter_headers).json()
    assert stats['qualified'] == 1
    inviter_after = client.get('/api/bootstrap', headers=inviter_headers).json()['profile']['coins']
    assert inviter_after == inviter_before + 250
