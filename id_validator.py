import re
from datetime import datetime

class IDCardValidator:
    WEIGHT = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    CHECK = ['1', '0', 'X', '9', '8', '7', '6', '5', '4', '3', '2']

    @classmethod
    def validate(cls, id_card):
        if not id_card:
            return False, "身份证号不能为空"
        id_card = id_card.upper().strip()
        if len(id_card) != 18:
            return False, "身份证号码必须为18位"
        pattern = r'^[1-9]\d{5}(18|19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\d{3}[\dX]$'
        if not re.match(pattern, id_card):
            return False, "身份证号码格式不正确"
        birth_year = int(id_card[6:10])
        age = datetime.now().year - birth_year
        if age < 8:
            return False, "年龄必须满8岁"
        total = sum(int(id_card[i]) * cls.WEIGHT[i] for i in range(17))
        remainder = total % 11
        if id_card[17] != cls.CHECK[remainder]:
            return False, "身份证校验码不正确"
        return True, "验证通过"