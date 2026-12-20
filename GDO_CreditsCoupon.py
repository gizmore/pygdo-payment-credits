from hashlib import sha256

from gdo.base.Application import Application
from gdo.base.GDO import GDO
from gdo.core.GDT_AutoInc import GDT_AutoInc
from gdo.core.GDT_String import GDT_String
from gdo.core.GDT_UInt import GDT_UInt
from gdo.core.GDT_User import GDT_User
from gdo.payment_credits.GDO_CreditsGift import GDO_CreditsGift


class GDO_CreditsCoupon(GDO):
    def gdo_cached(self):
        return False

    def gdo_columns(self):
        return [GDT_AutoInc('cc_id'), GDT_User('cc_owner').not_null(),
                GDT_String('cc_digest').ascii().maxlen(64).not_null().unique(),
                GDT_UInt('cc_amount').min(1).max(100000000).not_null(),
                GDT_UInt('cc_remaining').not_null()]

    @classmethod
    def issue(cls, owner, code, amount, limit):
        digest = sha256(code.encode()).hexdigest()
        if not 1 <= amount <= 100000000 or limit < 1 or cls.table().select().where(
                f"cc_digest='{digest}'").first().nocache().exec().fetch_object():
            raise ValueError('Invalid or duplicate credit coupon')
        cls.blank({'cc_owner': owner.get_id(), 'cc_digest': digest, 'cc_amount': str(amount),
                   'cc_remaining': str(limit)}).insert()

    @classmethod
    def redeem(cls, user, code):
        from gdo.payment_credits.method.gift_credits import grant_gift

        if not Application.db().is_in_transaction():
            raise RuntimeError('Redemption requires a transaction')
        digest = sha256(code.encode()).hexdigest()
        coupon = (cls.table().select().where(f"cc_digest='{digest}'")
                  .for_update().first().nocache().exec().fetch_object())
        if not coupon or int(coupon.gdo_val('cc_remaining')) < 1:
            raise ValueError('Unavailable coupon')
        owner = coupon.gdo_val('cc_owner')
        key = f'coupon:{coupon.get_id()}:{user.get_id()}'
        if GDO_CreditsGift.table().get_by_id(owner, key):
            raise ValueError('Already redeemed')
        amount = int(coupon.gdo_val('cc_amount'))
        grant_gift(owner, key, user, amount)
        coupon.increase('cc_remaining', -1)
        return amount
