"""Conservative pack-size evidence; no inferred quantity or calibrated probability."""
import re
import unicodedata
from decimal import Decimal

_UNITS={'kg':('mass',1000),'g':('mass',1),'l':('volume',1000),'ml':('volume',1)}
_PATTERN=re.compile(r'(?<![\w.,+\-−])(\d+(?:\.\d{1,3})?)\s*(kg|ml|g|l)(?!\w)')


def explicit_pack(text):
    """Only a single explicit mass/volume amount, not multipacks or fractions."""
    value=unicodedata.normalize('NFKC',text).casefold()
    if re.search(r'\d\s*[x×*/]\s*\d|\d,\d|\d\s*/',value):return None
    matches=list(_PATTERN.finditer(value))
    if len(matches)!=1:return None
    amount,unit=matches[0].groups()
    dimension,multiplier=_UNITS[unit]
    quantity=Decimal(amount)*multiplier
    return (dimension,quantity) if quantity>0 else None


def pack_conflict(ocr,catalogue_name):
    query=explicit_pack(ocr);product=explicit_pack(catalogue_name)
    return bool(query and product and query[0]==product[0] and query[1]!=product[1])


def guarded_score(score,barcode_match,ocr,catalogue_name):
    conflict=pack_conflict(ocr,catalogue_name)
    return (min(score,.49) if conflict else score),conflict
