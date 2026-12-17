import hashlib,json,re
def canonical_bytes(value):
 return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def digest(value):
 data=value if isinstance(value,bytes) else canonical_bytes(value)
 return hashlib.sha256(data).hexdigest()
def valid_digest(value):
 return isinstance(value,str) and bool(re.fullmatch(r"[0-9a-f]{64}",value))
def valid_ref(value,prefix=None):
 if not isinstance(value,str) or not re.fullmatch(r"[A-Z][A-Z0-9:_./-]{2,127}",value):return False
 return prefix is None or value.startswith(prefix)
