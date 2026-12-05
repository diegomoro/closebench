"""The six contracts use different billing bases and recognition rules."""
import random
from collections import Counter
from .common import pair, table

# File stem, native quantity/rate columns, ancillary amount, signed commercial terms.
MODELS = [
    ("seller marketplace with working-capital advances", "seller_clearing", "items sold", "unit selling price", "advance repayment",
     "We collect customer proceeds for sellers. Deduct the platform commission and the documented principal recovery from each seller's remittance. Only commission is income."),
    ("certified construction with retention", "quantity_survey", "accepted measures", "contract unit price", "disputed extra",
     "Earn the certified quantity at the contract unit price. The owner retains the stated percentage of certified value. Uncertified extras stay outside billings."),
    ("usage software sold through resellers", "meter_close", "accepted requests", "price per request", "service credit",
     "Deduct the contractual service credit before the reseller discount. The reseller owes the discounted price. The operator earns that net amount."),
    ("fund administration with delegated servicing", "fund_register", "eligible NAV blocks", "admin fee per block", "delegated fee",
     "Each row covers a separately administered share class and dealing date. Bill the block fee less the delegated fee. The stated percentage is the investor's contractual fee rebate on that net fee."),
    ("clinic group with capitation and quality holdbacks", "eligibility_roster", "covered member months", "capitation rate", "retro eligibility offset",
     "The payer owes the covered-member amount less the retro eligibility offset, then withholds the stated percentage pending its quality determination. That contingent amount is earned only upon separate written award. No awards this period."),
    ("freight brokerage with insured carrier pass-through", "freight_tickets", "accepted loads", "shipper tariff", "carrier linehaul",
     "Invoice the shipper at tariff. As disclosed agent, owe the carrier its documented linehaul plus the stated percentage of tariff for fuel. Earn the remainder.")
]

def rated(n, bps):
    return (n*bps+5000)//10000

def posting(kind, units, rate, ancillary, bps):
    gross = units*rate
    share = rated(gross, bps)
    if kind == 0:
        return {"1100":gross, "2210":-(gross-share-ancillary), "1150":-ancillary, "4000":-share}
    if kind == 1:
        return {"1100":gross-share, "1110":share, "4000":-gross}
    if kind in (2,3,4):
        fee = gross-ancillary
        return pair("1100", "4000", fee-rated(fee,bps))
    carrier = ancillary+share
    return {"1100":gross, "2000":-carrier, "4000":-(gross-carrier)}

def misbooked_twin(book, difficulty):
    """Which of the two equal-value enterprise tickets (0 or 1) was mishandled this month.

    A separate draw, so the main generator's stream (and every other generated file) is unchanged. It depends on the
    company's knobs, which are salted in test rounds, and on the month, never on the tickets' IDs or row order.
    """
    knobs = ",".join(f"{name}={book.k[name]}" for name in sorted(book.k))
    return random.Random(f"closebench-twin:{knobs}:{difficulty}:{book.month}").randrange(2)

def build(book, kind, difficulty, rng, old_rate, new_rate):
    month, index = book.month, book.index
    # The two tickets share batch, day, units, rate and ancillary amount; which one is mishandled is a coin flip
    # independent of ID, file order and work-order or cloud sequence.
    twin = misbooked_twin(book, difficulty)
    model, stem, qcol, pricecol, othercol, terms = MODELS[kind]
    size = [36, 84, 320, 1600, 20040][difficulty-1]
    batches = 4 if difficulty<4 else 12
    totals = [Counter() for _ in range(batches)]
    lines, newlines, mapping, revisions, dispatch = [], [], [], [], []
    special_delta = {}
    allocations = []
    principal = 0
    change = None
    for n in range(size):
        b = batches-1 if n==size-1 else (0 if n==1 else n % batches)
        day = 2+(b*25//(batches-1))
        batch = book.ref(f"B{b:02}")
        serial = book.ref(f"L{n:06}")
        new_id = book.ref(f"N{n+30007:X}")
        # Two assignments with the same economics may both be billable.
        if n % 19 != 1:
            units, rate = rng.randint(2,10), rng.randrange(900, 5001, 5)
            extra = rng.randrange(10, 220, 5)
        if n in (0,1):
            units, rate, extra = 80, 12000, 80000
        current_rate = new_rate if index>3 or (index==3 and day>=15) else old_rate
        leg = posting(kind, units, rate, extra, current_rate)
        totals[b].update(leg)
        if n==twin and index>=2 and (book.k['mix']+index)%3 != 1:
            # Only one of the two tickets was mishandled. Its equal-value twin was booked correctly.
            value = units*rate
            special_delta = [pair('2210','1150',extra),pair('1110','1100',rated(value,current_rate)),
                             pair('4000','1100',extra-rated(extra,current_rate)),pair('4000','1100',rated(value-extra,current_rate)),
                             pair('4000','1100',rated(value-extra,current_rate)),pair('4000','6100',-leg.get('2000',0))][kind]
            op_type=['principal_recovery','retention_split','service_credit','investor_rebate','quality_holdback','carrier_pass_through'][kind]
            cause=['Seller principal recovery was left in the remittance payable.','Retained consideration was reported as immediately billable.',
                   'The reseller receivable omitted the contractual service credit before discount.','The administration bill omitted the investor rebate.',
                   'The quality holdback was booked as earned before a written award.','The carrier pass-through inflated both revenue and expense.'][kind]
            ticket = new_id if index==4 else serial
            book.difference(op_type,special_delta,[ticket,batch,'CONTRACT']+(['AMEND'] if index==4 else []),cause,'board')
        if n in (0,1):
            # Billing support retains the posting components for these two enterprise tickets.
            actual_ticket = Counter(leg)
            if n==twin:
                actual_ticket.subtract(special_delta)
            for account,amount in sorted(actual_ticket.items()):
                if amount:
                    allocations.append((new_id if index==4 else serial,batch,account,amount))
        principal += extra
        if n == size-1:
            # Regenerated register replaces one price, never the whole batch.
            delta_rate = 75000 + 5000*difficulty
            revised = posting(kind,units,rate+delta_rate,extra,current_rate)
            change = {a:revised[a]-leg.get(a,0) for a in revised}
            totals[b].update(change)
            revisions.append((book.ref("R17"), serial,
                              batch, units, f"{(rate+delta_rate)/100:.2f}", f"{extra/100:.2f}", "approved final", f"{month}-28T16:45:00-04:00"))
        if index>=3 and (index==4 or day>=15):
            work_order=book.ref(f'WO{n:06}')
            dispatch.append((work_order, serial, batch))
            record=(new_id, work_order, f"{month}-{day:02}", batch, units, f"{rate/100:.2f}", f"{extra/100:.2f}")
            newlines.append(record)
            if n%7 and n!=size-1: mapping.append((serial,new_id))
        else:
            record=(serial, batch, f"{month}-{day:02}", units, rate, extra)
            lines.append(record)
        if n%271==0: # physical duplicate after file export resumes
            (newlines if index>=3 and (index==4 or day>=15) else lines).append(record)
    table(book.close/'enterprise_allocations.csv','ticket batch account signed_minor',allocations)
    if lines:
        table(book.exp/(stem+".csv"),"row_id batch earned_on quantity rate_minor ancillary_minor", lines)
    if newlines:
        table(book.exp/(stem+"_cloud.csv"),"ticket work_order local_date remittance units price_usd adjustment_usd",newlines)
        table(book.exp/"dispatch_archive.csv","work_order original_ticket remittance",dispatch)
        table(book.exp/"migration_crosswalk.csv","legacy_key cloud_ticket",mapping)
    table(book.exp/"approved_reissues.csv","row_id replaces remittance units price_usd adjustment_usd disposition signed_at",revisions)
    if kind==0:
        book.bank(book.ref("FUND"), 1,-principal, "Seller facility principal drawn", "1150")
    for b,legs in enumerate(totals):
        batch = book.ref(f"B{b:02}")
        day = 2+b*25//(batches-1)
        refs = [book.ref("R17"), revisions[0][1], batch, "CONTRACT"]
        if index>=3:
            refs.extend(["AMEND", book.ref(f"N{size-1+30007:X}"),book.ref(f"WO{size-1:06}")])
        actual = Counter(legs)
        if b==0:
            actual.subtract(special_delta)
        if b == batches-1 and index>=2:
            actual.subtract(change)
            book.difference("final_rate_omitted", change,refs,"The billed batch retained the superseded unit price.","board")
        book.entry(batch, day,legs,actual,"Certified billing run")
    table(book.exp/"billing_batches.csv","row_id closes_on status",[(book.ref(f"B{b:02}"),f"{month}-{2+b*25//(batches-1):02}","released") for b in range(batches)])
