from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from app.main import app
from app.db import SessionLocal
from app.models import User, PlayerVehicle, Ledger


def test_passive_income_is_persisted_and_not_double_collected():
    client = TestClient(app)
    telegram_id = 991230045
    headers = {'X-Telegram-Init-Data': f'{{"id":{telegram_id},"username":"income_test"}}'}
    boot = client.get('/api/bootstrap', headers=headers)
    assert boot.status_code == 200

    db = SessionLocal()
    try:
        user = db.query(User).filter_by(telegram_id=telegram_id).one()
        vehicle = db.query(PlayerVehicle).filter_by(user_id=user.id).one()
        vehicle.last_order_at = datetime.now(timezone.utc) - timedelta(hours=24)
        vehicle.condition = 100
        db.commit()
        before = user.coins
        before_ledger_count = db.query(Ledger).filter_by(user_id=user.id, reason='Passive ride completed').count()
    finally:
        db.close()

    first = client.post('/api/income/collect', headers=headers)
    assert first.status_code == 200
    payload = first.json()
    assert payload['completed'] > 0
    assert payload['profit'] > 0

    second = client.post('/api/income/collect', headers=headers)
    assert second.status_code == 200
    assert second.json()['completed'] == 0

    db = SessionLocal()
    try:
        user = db.query(User).filter_by(telegram_id=telegram_id).one()
        assert user.coins == before + payload['profit']
        assert db.query(Ledger).filter_by(user_id=user.id, reason='Passive ride completed').count() == before_ledger_count + payload['completed']
    finally:
        db.close()


def test_admin_catalog_changes_are_audited():
    client = TestClient(app)
    response = client.get('/admin/catalog', headers={'X-Admin-Key': 'change-me'})
    assert response.status_code == 200
    vehicle = response.json()[0]
    updated = client.patch(
        f"/admin/catalog/{vehicle['id']}",
        headers={'X-Admin-Key': 'change-me'},
        json={'price': vehicle['price']},
    )
    assert updated.status_code == 200
    assert updated.json()['price'] == vehicle['price']
    audit = client.get('/admin/audit', headers={'X-Admin-Key': 'change-me'})
    assert audit.status_code == 200
    assert any(row['action'] == 'catalog_vehicle_update' for row in audit.json())


def test_manual_order_endpoint_cannot_mint_currency():
    client = TestClient(app)
    headers = {'X-Telegram-Init-Data': '{"id":991230046,"username":"anti_mint"}'}
    client.get('/api/bootstrap', headers=headers)
    response = client.post('/api/orders/run', headers=headers)
    assert response.status_code == 410


def test_withdrawal_requires_earned_reward_balance():
    client = TestClient(app)
    headers = {'X-Telegram-Init-Data': '{"id":991230047,"username":"no_rewards"}'}
    client.get('/api/bootstrap', headers=headers)
    # A funded project reserve alone must not let every player withdraw.
    admin = {'X-Admin-Key': 'change-me'}
    client.put('/admin/settings/daily_reward_pool_nano', headers=admin, json={'value': '10000000000'})
    response = client.post('/api/ton/withdrawals', headers=headers, json={
        'address': 'EQ' + '1' * 46,
        'amount_nano': 100000000,
    })
    assert response.status_code == 410
    assert 'disabled' in response.json()['detail']


def test_payment_amount_is_server_defined_not_client_supplied():
    client = TestClient(app)
    headers = {'X-Telegram-Init-Data': '{"id":991230048,"username":"payment_price"}'}
    client.get('/api/bootstrap', headers=headers)
    response = client.post('/api/ton/payment-intent', headers=headers, json={
        'purpose': 'vehicle', 'catalog_id': 2, 'amount_nano': 1,
    })
    # No receiving wallet configured in the test environment: must fail closed.
    assert response.status_code == 410


def test_ton_reward_grants_are_disabled_in_game_only_release():
    client = TestClient(app)
    telegram_id = 991230049 + int(__import__('time').time())
    headers = {'X-Telegram-Init-Data': f'{{"id":{telegram_id},"username":"reward_liability"}}'}
    assert client.get('/api/bootstrap', headers=headers).status_code == 200
    admin = {'X-Admin-Key': 'change-me'}
    user = next(u for u in client.get('/admin/users', headers=admin).json() if u['telegram_id'] == telegram_id)
    grant = client.post(f"/admin/users/{user['id']}/rewards", headers=admin, json={
        'amount_nano': 1000000000, 'reason': 'QA reward grant',
    })
    assert grant.status_code == 410


def test_admin_totp_verifier_accepts_current_rfc6238_code():
    import base64, hashlib, hmac, struct, time
    from app.main import verify_totp
    secret = 'JBSWY3DPEHPK3PXP'
    counter = int(time.time()) // 30
    key = base64.b32decode(secret)
    digest = hmac.new(key, struct.pack('>Q', counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0f
    value = (struct.unpack('>I', digest[offset:offset+4])[0] & 0x7fffffff) % 1000000
    code = f'{value:06d}'
    assert verify_totp(secret, code)
    assert not verify_totp(secret, '000000' if code != '000000' else '999999')
