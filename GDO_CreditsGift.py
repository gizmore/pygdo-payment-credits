from gdo.base.GDO import GDO
from gdo.core.GDT_String import GDT_String
from gdo.core.GDT_User import GDT_User
from gdo.payment_credits.GDT_Credits import GDT_Credits


class GDO_CreditsGift(GDO):
    def gdo_cached(self):
        return False

    def gdo_columns(self):
        return [GDT_User('gift_owner').primary(),
                GDT_String('gift_key').maxlen(64).ascii().case_s().primary(),
                GDT_User('gift_recipient').not_null(),
                GDT_Credits('gift_amount').not_null()]
