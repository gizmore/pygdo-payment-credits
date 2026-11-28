from unittest.mock import MagicMock, patch

from gdotest.TestUtil import GDOTestCase
from gdo.base.Application import Application
from gdo.base.Render import Mode
from gdo.payment_credits.method.gift_credits import gift_credits


class GiftCreditsTest(GDOTestCase):
    def setUp(self):
        Application.mode(Mode.render_cli)

    def test_owner_only(self):
        self.assertEqual('owner', gift_credits().gdo_user_permission())
        self.assertTrue(gift_credits().gdo_needs_authentication())

    def make_method(self, user, amount):
        method = gift_credits()
        method.param_value = lambda key: {'user': user, 'amount': amount}[key]
        method.param_val = lambda key: 'request-key-123456789'
        method._raw_args = MagicMock()
        method._raw_args.args = {'request_key': 'request-key-123456789'}
        method._env_user = MagicMock()
        return method

    def test_rejects_invalid_amount_before_database_access(self):
        method = gift_credits()
        for amount in (0, -1, True, 100000001):
            method.param_value = lambda key: {'user': MagicMock(), 'amount': amount}[key]
            with self.assertRaises(ValueError):
                method.form_submitted()

    @patch('gdo.payment_credits.method.gift_credits.GDO_CreditsGift')
    @patch('gdo.payment_credits.method.gift_credits.module_payment_credits')
    @patch('gdo.payment_credits.method.gift_credits.GDO_UserSetting')
    @patch('gdo.payment_credits.method.gift_credits.Application.db')
    def test_gift_existing_balance(self, get_db, settings, module, gifts):
        db = get_db.return_value
        db.is_in_transaction.return_value = False
        user = MagicMock()
        user.get_id.return_value = '42'
        gifts.table.return_value.get_by_id.return_value = None
        method = self.make_method(user, 8)
        method.redirect_msg = MagicMock(return_value='ok')
        self.assertEqual('ok', method.form_submitted())
        settings.table.return_value.get_by_id.return_value.increase.assert_called_once_with('uset_val', 8)
        db.begin.assert_called_once()
        db.commit.assert_called_once()
        db.rollback.assert_not_called()

    @patch('gdo.payment_credits.method.gift_credits.GDO_CreditsGift')
    @patch('gdo.payment_credits.method.gift_credits.GDO_UserSetting')
    @patch('gdo.payment_credits.method.gift_credits.Application.db')
    def test_failure_rolls_back(self, get_db, settings, gifts):
        db = get_db.return_value
        db.is_in_transaction.return_value = False
        settings.table.return_value.get_by_id.side_effect = RuntimeError('failure')
        gifts.table.return_value.get_by_id.return_value = None
        method = self.make_method(MagicMock(), 8)
        with self.assertRaises(RuntimeError):
            method.form_submitted()
        db.rollback.assert_called_once()
        db.commit.assert_not_called()

    @patch('gdo.payment_credits.method.gift_credits.module_payment_credits')
    @patch('gdo.payment_credits.method.gift_credits.GDO_UserSetting')
    @patch('gdo.payment_credits.method.gift_credits.GDO_CreditsGift')
    @patch('gdo.payment_credits.method.gift_credits.Application.db')
    def test_retry_does_not_increment(self, get_db, gifts, settings, module):
        get_db.return_value.is_in_transaction.return_value = False
        user = MagicMock()
        user.get_id.return_value = '42'
        previous = gifts.table.return_value.get_by_id.return_value
        previous.gdo_val.side_effect = lambda key: {'gift_recipient': '42', 'gift_amount': '8'}[key]
        method = self.make_method(user, 8)
        method.redirect_msg = MagicMock(return_value='ok')
        self.assertEqual('ok', method.form_submitted())
        settings.table.assert_not_called()
        get_db.return_value.commit.assert_called_once()

    @patch('gdo.payment_credits.method.gift_credits.GDO_UserSetting')
    @patch('gdo.payment_credits.method.gift_credits.GDO_CreditsGift')
    @patch('gdo.payment_credits.method.gift_credits.Application.db')
    def test_reused_key_with_different_details_rolls_back(self, get_db, gifts, settings):
        get_db.return_value.is_in_transaction.return_value = False
        previous = gifts.table.return_value.get_by_id.return_value
        previous.gdo_val.side_effect = lambda key: {'gift_recipient': '42', 'gift_amount': '8'}[key]
        user = MagicMock()
        user.get_id.return_value = '42'
        method = self.make_method(user, 9)
        with self.assertRaises(ValueError):
            method.form_submitted()
        settings.table.assert_not_called()
        get_db.return_value.rollback.assert_called_once()

    @patch('gdo.payment_credits.method.gift_credits.Application.db')
    def test_missing_request_key_never_starts_transaction(self, get_db):
        method = self.make_method(MagicMock(), 8)
        method._raw_args.args = {}
        with self.assertRaises(ValueError):
            method.form_submitted()
        get_db.assert_not_called()
