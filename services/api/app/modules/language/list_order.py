"""Recognize explicit product-first lines without guessing OCR/ASR characters."""
import re


def normalize_product_first(value,name,number,unit):
    # Match entire comma/newline/semicolon-separated fields only. Never
    # reinterpret an ambiguous mixed sentence, fraction or signed quantity.
    pattern=re.compile(r'\s*('+name+r')\s+('+number+r')\s*('+unit+r')\s*')
    fields=re.split(r'([,;\n])',value)
    # A comma between digits may be a decimal/grouping separator. Leave the
    # original text untouched so the existing grammar can reject it.
    if re.search(r'\d,\s*\d',value):return value
    for i in range(0,len(fields),2):
        m=pattern.fullmatch(fields[i])
        if m:fields[i]=m[2]+' '+m[3]+' '+m[1]
    return ''.join(fields)
