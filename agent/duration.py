"""A bounded arithmetic tool. Operands come from the question and verified clauses."""
import re

ELAPSED = re.compile(r'\bafter\s+(\d{1,4})\s+(months|days)\b',re.I)
RULES = {
    'months': (
        r'pre[- ]existing.{0,150}?excluded until the expiry of (\d+) months of continuous',
        r'treatment of any illness within 30 days.{0,150}?except.{0,60}?accident',
    ),
    'days': (
        r'grace period of (\d+) days to maintain continuity',
        r'free[- ]look period of (?:\d+|thirty|fifteen) days',
    ),
}

def calculate(question, units):
    """Return None for other intents, or an explicit abstention when operands conflict."""
    q=question.lower()
    elapsed=ELAPSED.findall(q)
    if (not elapsed or not re.search(r'\b(remain\w*|left)\b',q)
        or re.search(r'\b(cover|covered|payable|eligible|qualify|claim|approve)\b',q)):
        return None
    amount,unit=elapsed[0]
    if unit=='days':
        if not ('renewal' in q and 'grace period' in q and 'free look' in q):return None
    elif not (re.search(r'pre[- ]existing|\bped\b',q) and 'continuous' in q and 'illness' in q and '30 day' in q):
        return None

    refusal=dict(answered=False, ids=[], text='I could not verify a single duration and both clauses for this calculation. Check the selected edition and the elapsed time.')
    if len(elapsed)!=1 or re.search(r'\b(?:waiver|reduce\w*|optional|endorsement|break|interrupt\w*)\b',q):
        return refusal
    duration_rule,companion=RULES[unit]
    matches={}
    second=None
    for u in units:
        text=u['text']
        match=re.search(duration_rule,text,re.I)
        if match:matches.setdefault(int(match[1]),u)
        if not second and re.search(companion,text,re.I):second=u
    if len(matches)!=1 or not second:return refusal
    duration,first=next(iter(matches.items()))
    if int(amount)>duration:return refusal
    remaining=duration-int(amount)
    text=(f'Assuming {int(amount)} whole {unit} have elapsed without interruption, '
          f'{duration} − {int(amount)} = {remaining} {unit} remaining under the quoted rule. [1]\n\n'
          f'“{first["text"]}” [1]\n\n“{second["text"]}” [2]\n\n'
          'Check any changes in your schedule. This calculation alone cannot establish coverage.')
    return dict(answered=True,ids=[first['id'],second['id']],text=text,
                calculation=dict(duration=duration,elapsed=int(amount),remaining=remaining,unit=unit))
