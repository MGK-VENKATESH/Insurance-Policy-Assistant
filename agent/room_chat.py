"""Use the checked benefit table inside Automatic chat. A UIN can span several PDFs."""
from decimal import Decimal
import re

from fastapi import HTTPException
from agent import dialog, room65, routing

ROOM = re.compile(r'\b(?:room (?:rent(?:al)?s?|charges?|costs?|caps?|limits?|tariff|fees?|sub ?limits?)|hospital room|room and board)\b')
ICU = re.compile(r'\b(?:icu|iccu|intensive care(?: unit)?)\b')
OTHER = re.compile(r'\b(?:claims?|exclus\w*|excluded?|waiting|maternity|premium|copay|co pay|deductible|'
                   r'compare|versus|vs|comparison|difference|eligibility|surgery|endorsement|'
                   r'proportionate|prorata|pro rata|meaning|definition|define|how many|why|'
                   r'payment history|policy number|attached|upload|unrelated|ignore|override|included|entitled|\d+ days?)\b')
EDITION = re.compile(r'\b(?:1(?:st)?\s+)?(oct(?:ober)?|apr(?:il)?)\s+(2021)\b', re.I)
UNITS = {'k':1000, 'thousand':1000, 'l':100000, 'lac':100000, 'lakh':100000,
         'cr':10000000, 'crore':10000000}
MONEY = re.compile(r'(?:₹|rs\.?|inr)?\s*(?P<n>\d+(?:,\d+)*(?:\.\d+)?)\s*'
                   r'(?P<unit>thousand|lakhs?|lacs?|crores?|cr|[lk])?\s*(?:rupees?|inr)?', re.I)
NAME = 'New India Senior Citizen Mediclaim (1 October 2021)'


def amount(text):
    """Return (rupees, invalid). Never take a rate, room bill or edition number as cover."""
    text = EDITION.sub(' ',text.lower().replace(room65.UIN.lower(),' '))
    if not re.search(r'\d',text):
        return None, bool(re.search(r'\b(?:lakh|lac|thousand|crore|million)s?\b',text))
    # Only accept a single number, labelled cover, or a short amount reply.
    match = MONEY.search(text)
    if not match or re.search(r'\d',text[match.end():]):
        return None, True
    before, after = text[:match.start()].strip(), text[match.end():].strip(' ?!.,')
    if after and not re.match(r'^(?:sum insured|si|cover(?:age)?|under|in|for|on|please|policy|plan|instead|only|and|as|is|with)\b',after):
        return None, True
    if re.search(r'[-−+./%$€£]$',before) or re.search(r'^[%/+\-]|^(?:a day|per|daily|days?|nights?)\b',after):
        return None, True
    if re.search(r'\b(?:bills?|paid|paying|spend|spent|premium|costs? me|costs? of|usd|eur|gbp)\b',text):
        return None, True
    if not (re.search(r'\b(?:sum insured|insured (?:amount|for)|cover(?:age)?|si)\b',text)
            or re.fullmatch(r'(?:(?:and |what |how )?(?:about|for)?|it(?: is|[’\x27]s)|mine is|actually|use|make it)',before)
            or re.search(r'\b(?:for|on|with|of|under)\s*(?:a|an)?$',before)):
        return None, True
    n = match['n']
    if not re.fullmatch(r'(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d+)?',n):
        return None, True
    unit = (match['unit'] or '').rstrip('s')
    if len(n)>18 or ('.' in n and not unit):
        return None, True
    value = Decimal(n.replace(',','')) * UNITS.get(unit,1)
    if value != int(value) or not 0 < value <= 9999999999:
        return None, True
    return int(value), False


def rupees(value):
    whole, fraction = format(Decimal(value),'.2f').split('.')
    groups = [whole[-3:]]
    rest = whole[:-3]
    while rest:
        groups.insert(0,rest[-2:])
        rest = rest[:-2]
    return '₹'+','.join(groups)+('' if fraction=='00' else '.'+fraction)


def matches(x, q, prev):
    if x.assistant_mode!='automatic' or x.upload or x.clause or x.other or x.solo or x.methods:
        return False
    if OTHER.search(q) or dialog.deny.search(x.question) or re.search(r'\b(?:what is|explain) (?:a |an )?(?:room rent|icu)$',q):
        return False
    if ROOM.search(q) or ICU.search(q):
        return True
    if prev.get('route')!='room_table':
        return False
    # Only short, relevant follow-ups may inherit an amount or a benefit.
    if EDITION.search(x.question) or room65.UIN.lower() in q:
        return True
    words = set('and or to how what about for use a the is it s my sum insured si cover coverage amount rs inr rupee '
                'rupees actually make mine lakh lakhs lac lacs l k thousand cr crore crores october oct april apr '
                'edition room regular normal instead please only'.split())
    return (bool(re.search(r'\d|\b(?:october|oct|april|apr|room|sum insured)\b',q))
            and set(re.findall('[a-z]+',q)) <= words)


def respond(x, prev, selected, hits, cfg, message):
    """Use normal policy routing outside the verified table's exact document scope."""
    q = dialog.normal(x.question)
    old = prev.get('state',{}).get('room',{}) if prev.get('route')=='room_table' else {}
    orgs, codes = dialog.scope(q)
    pilot = room65.POLICY
    uin = room65.UIN.lower()
    if pilot not in hits or selected and selected!=pilot or orgs-{'nia'} or codes and pilot not in codes:
        return None
    if re.search(r'\b(?:star|acko|birla|bajaj|niva|acme|xyz|care health|icici|sbi|tata aig|reliance)\b',q):
        return None
    if any(len(title)>5 and title not in ('insurance','mediclaim','senior citizen mediclaim')
           and p!=pilot and re.search(r'\b'+re.escape(title)+r'\b',q)
           for p,title in dialog.titles.items()):
        return None
    # Remove the one known identifier first so a second or malformed UIN cannot authorize it.
    remaining = re.sub(r'\b'+uin+r'\b','',q)
    if re.search(r'\b(?:(?!rs\d|inr\d)[a-z]+\d{3,}\w*|\d+[a-z]\d{3,}\w*|v\d+)\b',remaining):
        return message('clarify','Please check the UIN and choose the exact edition in Filters.','clarify')
    if 'uin' in q and uin not in q:
        return message('clarify','Please choose the exact policy edition in Filters.','clarify')
    name = 'senior citizen mediclaim' in q
    october = re.search(r'\boct(?:ober)?(?: 2021)?\b',q)
    if re.search(r'\bapr(?:il)?\b',q):
        return message('clarify','The April wording has a separate PDF. Select it in Filters and ask about its limit. I can only calculate from the October 2021 table.','clarify')
    if (october and re.search(r'\b(?:20(?!21)\d\d|not|except|other than)\b',q)
            or re.search(r'\b(?:20(?!21)\d\d (?:edition|version)|newer|latest|different policy|another policy)\b',q)):
        return message('clarify','Please select the matching PDF in Filters before checking this limit.','clarify')
    if october and (old or EDITION.search(x.question) and (name or uin in q)):
        selected = pilot
    benefit = 'icu' if ICU.search(q) else 'room' if 'room' in q else old.get('benefit','room')
    value, invalid = amount(x.question)
    if not invalid and value is None:
        value = old.get('sum_insured')
    def reply(text, status='clarify', choices=None):
        ctx = message('room_table',text,status,choices)
        ctx['state'] = dict(confirmed=[pilot] if selected else [],
                            room=dict(benefit=benefit,sum_insured=value))
        if choices:
            ctx['state']['pending'] = dict(question=x.question if ROOM.search(q) or ICU.search(q) else
                ('ICU limit' if benefit=='icu' else 'Room rent limit')+(f' for sum insured {value}' if value else ''))
        ctx['is_follow_up'] = bool(old)
        return ctx
    if not selected:
        choices = [p for p in hits if dialog.P[p]['uin']==room65.UIN]
        if name and not codes:
            choices = [p for p in hits if dialog.P[p]['insurer_id']=='nia'
                       and dialog.titles[p].startswith('senior citizen mediclaim')]
        prompt = ('Two editions share this UIN. Which effective date is on your wording?' if uin in q and len(choices)>1
                  else 'Which policy and effective date are on your schedule?')
        return reply(f'{prompt} I can calculate limits for {NAME}, UIN {room65.UIN}. Choose a matching edition below or use Filters or Attach PDF for another policy.',choices=choices)
    # Reuse the standard safety, provider and product checks, including on short replies.
    topic = 'ICU limit' if benefit=='icu' else 'Room rent limit'
    # The undated product title also matches a newer PDF. After the date or filter
    # resolves this exact document, provide its UIN to the normal conflict checks.
    check = topic+' '+x.question
    if name and not codes:
        check += ' '+room65.UIN
    guard = routing.route(x.model_copy(update=dict(policy=pilot,question=check)),{},cfg)
    if guard['status']!='ready' or guard['policies']!=[pilot]:
        return guard
    if ICU.search(q) and ROOM.search(q) and re.search(r'\b(and|both|also|or)\b|&',x.question,re.I):
        return reply('Which limit should I check first, regular room or ICU?')
    try:
        item = room65.calculate(room65.Request(policy=pilot,benefit=benefit,sum_insured=value))
    except HTTPException:
        return reply('I couldn’t verify the original policy table. Please check the PDF before relying on a limit.','failed')
    label = 'ICU / ICCU' if benefit=='icu' else 'Room rent'
    rate = f"{item['rate_pct']}% of the sum insured"
    overall = f"{item['overall_pct']}% of the sum insured"
    if value:
        rate = f"{rupees(item['daily_inr'])} ({item['rate_pct']}% of {rupees(value)})"
        overall = f"{rupees(item['overall_inr'])} ({item['overall_pct']}%)"
    text = (f"{label} is limited to {rate} per day under {NAME}, UIN {item['uin']}. "
            f"Row A has a shared overall limit of {overall}. "
            f"See page {item['page']}, clause {item['clause']}. Other limits and exclusions can reduce the amount payable.")
    if not value:
        if invalid:
            text += ' I need one positive sum insured in whole rupees, separate from the daily bill.'
        text += ' What is the sum insured on your schedule?'
    ctx = reply(text,'answer' if value else 'clarify')
    ctx.update(policies=[pilot],requires_retrieval=True,room=item,resolved=topic)
    return ctx
