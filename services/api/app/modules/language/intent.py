"""Conservative deterministic extraction for a small, explicit vocabulary.

This is text interpretation, not ASR or comprehensive translation. Ambiguous or
unrecognised requests must be clarified before any consequential operation.
"""
import re
from decimal import Decimal
from pydantic import BaseModel, Field
from typing import Literal

ALIASES={'rice':['rice','akki','ಅಕ್ಕಿ','चावल','బియ్యం'], 'oil':['oil','enne','ಎಣ್ಣೆ','तेल','నూనె'], 'milk':['milk','haalu','ಹಾಲು','दूध','పాలు'], 'sugar':['sugar','sakkare','ಸಕ್ಕರೆ','चीनी','పంచదార']}
NUMBERS={'one':'1','two':'2','three':'3','four':'4','five':'5','ondu':'1','eradu':'2','mooru':'3','ek':'1','do':'2','एक':'1','दो':'2','तीन':'3','ಒಂದು':'1','ಎರಡು':'2','ఒకటి':'1','రెండు':'2'}
UNITS={'kg':'kg','kilo':'kg','kilogram':'kg','ಕೆಜಿ':'kg','किलो':'kg','కిలో':'kg','l':'l','litre':'l','liter':'l','ಲೀಟರ್':'l','लीटर':'l','లీటర్':'l','packet':'pcs','packets':'pcs','pcs':'pcs','piece':'pcs'}

class Item(BaseModel):
    product: str
    quantity: Decimal = Field(gt=0,le=1000,allow_inf_nan=False)
    unit: Literal['kg','l','pcs']

class Intent(BaseModel):
    language: Literal['en','kn','hi','te']
    items: list[Item]
    budget_paise: int | None = Field(default=None,gt=0)
    clarification: list[str]
    action: Literal['shopping','clarification']='shopping'


def parse(text: str, language: str='en') -> Intent:
    if language not in ('en','kn','hi','te') or not text.strip() or len(text)>2000: raise ValueError('invalid text or language')
    text=text.casefold(); numbers='|'.join(map(re.escape,NUMBERS)); units='|'.join(map(re.escape,UNITS))
    alias_map={alias:name for name,aliases in ALIASES.items() for alias in aliases}
    names='|'.join(re.escape(a) for a in sorted(alias_map,key=len,reverse=True))
    pattern=re.compile(r'(?<!\w)(\d+(?:\.\d+)?|'+numbers+r')\s*('+units+r')\s*('+names+r')(?!\w)',re.UNICODE)
    items=[]; issues=[]; spans=[]
    for match in pattern.finditer(text):
        number=NUMBERS.get(match.group(1),match.group(1)); unit=UNITS[match.group(2)]
        items.append(Item(product=alias_map[match.group(3)],quantity=Decimal(number),unit=unit))
        spans.append(match.span(3))
    for alias in alias_map:
        for mention in re.finditer(r'(?<!\w)'+re.escape(alias)+r'(?!\w)',text):
            if not any(start<=mention.start() and mention.end()<=end for start,end in spans):
                issues.append('A product mention needs an explicit quantity and unit.')
                break
    if not items: issues.append('Specify each product with a quantity and unit.')
    if len({x.product for x in items})!=len(items): issues.append('Repeated products need clarification.')
    budget_match=re.search(r'(?:₹|rs\.?|rupees?)\s*(\d+(?:\.\d{1,2})?)',text)
    budget=int(Decimal(budget_match.group(1))*100) if budget_match else None
    return Intent(language=language,items=items,budget_paise=budget,clarification=issues,action='clarification' if issues else 'shopping')
