"""Conservative, multilingual grammar. Unknown words require clarification.

Recognized quantities are never inferred; exact SKU binding is a separate step.
This is an alias-assisted baseline, not unrestricted natural language understanding.
"""
import re
import unicodedata
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel,Field
from .list_order import normalize_product_first

ALIASES={
 'rice':['rice','akki','ಅಕ್ಕಿ','चावल','బియ్యం'],
 'oil':['oil','cooking oil','enne','ಎಣ್ಣೆ','तेल','నూనె'],
 'milk':['milk','haalu','halu','ಹಾಲು','दूध','పాలు'],
 'sugar':['sugar','sakkare','ಸಕ್ಕರೆ','चीनी','పంచదార'],
 'wheat flour':['wheat flour','atta','ಗೋಧಿ ಹಿಟ್ಟು','आटा','గోధుమ పిండి'],
 'toor dal':['toor dal','togari bele','ತೊಗರಿ ಬೇಳೆ','अरहर दाल','కందిపప్పు'],
 'salt':['salt','uppu','ಉಪ್ಪು','नमक','ఉప్పు'],
 'tea':['tea','chaha','ಚಹಾ','चाय','టీ'],
 'curd':['curd','mosaru','ಮೊಸರು','दही','పెరుగు'],
 'bread':['bread','ಬ್ರೆಡ್','ब्रेड','బ్రెడ్'],
}
NUMBERS={'one':'1','two':'2','three':'3','four':'4','five':'5','six':'6','seven':'7','eight':'8','nine':'9','ten':'10','half':'0.5',
 'ondu':'1','eradu':'2','mooru':'3','naalku':'4','aidu':'5','ardu':'0.5',
 'ek':'1','do':'2','teen':'3','char':'4','paanch':'5','aadha':'0.5',
 'एक':'1','दो':'2','तीन':'3','चार':'4','पाँच':'5','आधा':'0.5',
 'ಒಂದು':'1','ಎರಡು':'2','ಮೂರು':'3','ನಾಲ್ಕು':'4','ಐದು':'5','ಅರ್ಧ':'0.5',
 'ఒకటి':'1','రెండు':'2','మూడు':'3','నాలుగు':'4','ఐదు':'5','అర':'0.5',
 'okati':'1','rendu':'2','moodu':'3'}
UNITS={'kg':'kg','kgs':'kg','kilo':'kg','kilos':'kg','kilogram':'kg','kilograms':'kg','ಕೆಜಿ':'kg','किलो':'kg','కిలో':'kg',
 'g':'g','gram':'g','grams':'g','ಗ್ರಾಂ':'g','ग्राम':'g','గ్రాములు':'g',
 'l':'l','litre':'l','litres':'l','liter':'l','liters':'l','ಲೀಟರ್':'l','लीटर':'l','లీటర్':'l',
 'ml':'ml','millilitre':'ml','millilitres':'ml','ಮಿಲಿ':'ml','मिलीलीटर':'ml','మిల్లీలీటర్':'ml',
 'packet':'pcs','packets':'pcs','pcs':'pcs','piece':'pcs','pieces':'pcs','ಪ್ಯಾಕೆಟ್':'pcs','पैकेट':'pcs','ప్యాకెట్':'pcs',
 'pack':'pack','packs':'pack'}
LANGUAGES=('en','kn','hi','te')
CONNECTORS=('i','need','want','please','buy','get','me','give','and','with','for','under','within','budget','only','of',
 'matte','beku','kodi','ಮತ್ತು','ಬೇಕು','ಕೊಡಿ','ನನಗೆ','ದಯವಿಟ್ಟು',
 'aur','chahiye','mujhe','और','चाहिए','मुझे','दीजिए','कृपया',
 'mariyu','kavali','naaku','మరియు','కావాలి','నాకు','దయచేసి')

def normalize(value):
    value=unicodedata.normalize('NFKC',value).casefold()
    return ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in value)

def alternatives(values):
    return '|'.join(re.escape(a) for a in sorted(values,key=len,reverse=True))

NUMBER=r'(?:\d+(?:\.\d+)?|'+alternatives(NUMBERS)+')'
UNIT=r'(?:'+alternatives(UNITS)+')'
ALIAS_MAP={alias:name for name,aliases in ALIASES.items() for alias in aliases}
NAME=r'(?:'+alternatives(ALIAS_MAP)+')'
# Check neighboring Unicode letters/marks separately: Python \w excludes some Indic marks.
def bounded(value,start,end):
    def word(c):return bool(c) and (c.isalnum() or unicodedata.category(c).startswith('M') or c=='_')
    return not word(value[start-1] if start else '') and not word(value[end] if end<len(value) else '')

class Item(BaseModel):
    product:str
    quantity:Decimal=Field(gt=0,le=1000,allow_inf_nan=False,decimal_places=3)
    unit:Literal['kg','g','l','ml','pcs','pack']

class Intent(BaseModel):
    language:Literal['en','kn','hi','te']
    items:list[Item]
    budget_paise:int|None=Field(default=None,gt=0)
    clarification:list[str]
    action:Literal['shopping','clarification']='shopping'

def parse(text:str,language:str='en')->Intent:
    if language not in LANGUAGES or not text.strip() or len(text)>2000:raise ValueError('invalid text or language')
    value=normalize_product_first(normalize(text),NAME,NUMBER,UNIT);items=[];issues=[];spans=[]
    # Reject numeric fragments instead of interpreting .5 as 5 or a
    # fraction/grouped number as its last numeric fragment.
    if re.search(r'(?<!\d)\.\d|\d[,/]\s*\d|\d\s*/\s*\d',value):
        issues.append('Use a leading zero and decimal point, e.g. 0.5; fractions and grouped numbers require clarification.')
    pattern=re.compile(r'('+NUMBER+r')\s*('+UNIT+r')\s+('+NAME+r')')
    for m in pattern.finditer(value):
        if not bounded(value,*m.span()):continue
        try:
            qty=Decimal(NUMBERS.get(m[1],m[1]));unit=UNITS[m[2]]
            if unit in ('pcs','pack') and qty!=qty.to_integral_value():raise ValueError('whole packages required')
            items.append(Item(product=ALIAS_MAP[m[3]],quantity=qty,unit=unit))
        except ValueError:issues.append('Use a positive quantity with at most three decimals; whole packages only.')
        spans.append(m.span())
    budget=None
    for m in re.finditer(r'(?:₹|rs\.?|rupees?|inr|ರೂಪಾಯಿ|रुपये|రూపాయలు)\s*(\d+(?:\.\d{1,2})?)',value):
        if not bounded(value,*m.span()):continue
        amount=int(Decimal(m[1])*100)
        if amount<=0 or amount>100000000 or budget is not None:issues.append('Specify one positive budget of at most ₹10,00,000.')
        else:budget=amount
        spans.append(m.span())
    residual=list(value)
    for a,b in spans:residual[a:b]=' '*(b-a)
    remaining=''.join(residual)
    for m in re.finditer(alternatives(CONNECTORS),remaining):
        if bounded(remaining,*m.span()):residual[m.start():m.end()]=' '*(m.end()-m.start())
    if any(c.isalnum() or unicodedata.category(c).startswith('M') or (not c.isspace() and c not in ',.;!?।:') for c in ''.join(residual)):
        issues.append('Some words, products or preferences were not understood. Review the request or use the catalogue.')
    if not items:issues.append('Specify each product with a quantity and unit.')
    if len({x.product for x in items})!=len(items):issues.append('Repeated products need clarification.')
    if len(items)>30:issues.append('Use at most 30 different products.')
    return Intent(language=language,items=items,budget_paise=budget,clarification=issues,
        action='clarification' if issues else 'shopping')

COMMANDS={
 'receive':['receive','add stock','add','ಸ್ಟಾಕ್ ಸೇರಿಸಿ','ಸೇರಿಸಿ','स्टॉक जोड़ें','जोड़ें','స్టాక్ జోడించండి','జోడించండి'],
 'offline-sale':['sell','record sale','offline sale','ಮಾರಾಟ','बिक्री','అమ్మకం'],
 'check':['check stock','stock check','ಸ್ಟಾಕ್ ಪರಿಶೀಲಿಸಿ','स्टॉक जांचें','స్టాక్ తనిఖీ'],
 'reorder':['review reorder','reorder suggestion','ಮರುಆದೇಶ','रीऑर्डर','రీ ఆర్డర్']
}
def parse_stock_command(value:str,unit:str):
    """Only selected-SKU drafts; no database writes or inferred stock corrections."""
    value=normalize(value).strip().rstrip('.!?।')
    for action,aliases in COMMANDS.items():
        for alias in aliases:
            if action in ('check','reorder') and value==alias:
                return {'action':action,'quantity':None,'requires_confirmation':True}
            if action in ('receive','offline-sale'):
                match=re.fullmatch(re.escape(alias)+r'\s+('+NUMBER+r')\s*('+UNIT+r')',value)
                if not match:continue
                qty=Decimal(NUMBERS.get(match[1],match[1]))
                if UNITS[match[2]]!=unit or qty<=0 or qty>1000 or qty!=qty.quantize(Decimal('.001')) or (unit in ('pcs','pack') and qty!=qty.to_integral_value()):
                    raise ValueError('Quantity/unit does not match selected SKU')
                return {'action':action,'quantity':str(qty),'requires_confirmation':True}
    raise ValueError('Select a product first and say add stock 2 kg, sell 2 kg, check stock, or review reorder using its actual unit.')
