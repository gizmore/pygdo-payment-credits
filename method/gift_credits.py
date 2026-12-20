import re
import secrets

from gdo.base.Application import Application
from gdo.core.GDO_UserSetting import GDO_UserSetting
from gdo.core.GDT_User import GDT_User
from gdo.form.MethodForm import MethodForm
from gdo.form.GDT_Hidden import GDT_Hidden
from gdo.payment_credits.GDT_Credits import GDT_Credits
from gdo.payment_credits.GDO_CreditsGift import GDO_CreditsGift
from gdo.payment_credits.module_payment_credits import module_payment_credits


class gift_credits(MethodForm):
    """Allow the owner to grant credits to a user."""

    def gdo_user_permission(self) -> str | None:
        return 'owner'

    def gdo_transactional(self):
        return False

    def gdo_create_form(self, form):
        form.add_field(GDT_User('user').not_null().positional().with_completion())
        form.add_field(GDT_Credits('amount').label('gift_credits_amount').tooltip('tt_gift_credits_amount')
                       .min(1).max(100000000).not_null().positional())
        form.add_field(GDT_Hidden('request_key').initial(secrets.token_urlsafe(24)))
        super().gdo_create_form(form)

    def form_submitted(self):
        user = self.param_value('user')
        amount = self.param_value('amount')
        if not isinstance(amount, int) or isinstance(amount, bool) or not 1 <= amount <= 100000000:
            raise ValueError('Invalid credit amount')
        request_key = self.param_val('request_key')
        if 'request_key' not in self._raw_args.args or not isinstance(request_key, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,64}', request_key):
            raise ValueError('A valid gift request key is required')
        db = Application.db()
        if db.is_in_transaction():
            raise RuntimeError('Cannot gift credits inside another transaction')
        db.begin()
        try:
            owner = self._env_user
            if not owner.select().where(owner.pk_where()).for_update().exec().fetch_assoc():
                raise ValueError('Gift owner no longer exists')
            previous = GDO_CreditsGift.table().get_by_id(owner.get_id(), request_key)
            if previous:
                if previous.gdo_val('gift_recipient') != str(user.get_id()) or int(previous.gdo_val('gift_amount')) != amount:
                    raise ValueError('Gift request key already used with different details')
                db.commit()
                return self.redirect_msg(module_payment_credits.instance().href('gift_credits'),
                                         'msg_credits_gifted', (amount, user.render_name()))
            grant_gift(owner.get_id(), request_key, user, amount)
            db.commit()
        except BaseException:
            db.rollback()
            raise
        return self.redirect_msg(module_payment_credits.instance().href('gift_credits'), 'msg_credits_gifted',
                                 (amount, user.render_name()))


def grant_gift(owner_id, key, user, amount):
    """Caller owns the transaction and locks the gift source."""
    if not user.select().where(user.pk_where()).for_update().exec().fetch_assoc():
        raise ValueError('Gift recipient no longer exists')
    GDO_CreditsGift.blank({'gift_owner': owner_id, 'gift_key': key,
                           'gift_recipient': user.get_id(), 'gift_amount': str(amount)}).insert()
    setting = GDO_UserSetting.table().get_by_id(user.get_id(), 'credits')
    if setting is None:
        setting = GDO_UserSetting.blank({'uset_user': user.get_id(), 'uset_key': 'credits', 'uset_val': '0'}).insert()
    setting.increase('uset_val', amount)
