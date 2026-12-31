"""公开/业务响应边界。仅处理展示副本，不改审计和原件。"""
import re

PRIVATE = re.compile(r"[\w.+-]+@[\w.-]+|\d{17}[\dXx]|\+?\d(?:[ \t()\-]*\d){6,}")
YEARS = re.compile(r"(?:19|20)\d{2}-(?:19|20)\d{2}")


def mask(text):
    def replace(m):
        if YEARS.fullmatch(m[0]) and not re.search(r'电话|手机|联系方式|座机',text[max(0,m.start()-8):m.start()]):
            return m[0]
        return '[已隐藏]'
    return PRIVATE.sub(replace, text)


def redact(data):
    if isinstance(data,list):
        return [redact(x) for x in data]
    if not isinstance(data,dict):
        return data
    out={}
    for key,v in data.items():
        if key in ('phone','email') and v:
            out[key]='••••'+v[-2:] if key=='phone' and len(v)>4 else '已隐藏'
        elif key in ('quote','file_name','gap','gaps','reason','review_opinion','opinion',
                     'facts','items','unknowns','note','proof','source','finding_text') and isinstance(v,str):
            out[key]=mask(v)
        else:
            out[key]=redact(v)
    return out


def validate_rules(c,items):
    from .errors import bad_request
    blocked=c.execute('SELECT blocked FROM tenant').fetchone()[0].splitlines()
    for item in items:
        if any(word and word.casefold() in ''.join(item['label'].split()).casefold() for word in blocked):
            raise bad_request('条件触及企业限制词，请改用与岗位相关的能力描述',{'criteria':'请核对限制词'})
