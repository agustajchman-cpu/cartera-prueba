from __future__ import annotations
import datetime as dt
import json
import urllib.request
from functools import lru_cache
from pathlib import Path
UA_SEC = {'User-Agent': 'mi-cartera uso-personal contacto@example.com'}
UA_NQ = {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'}
RAIZ = Path(__file__).resolve().parents[1]
GICS_A_YAHOO = {'Information Technology': 'Technology', 'Financials': 'Financial Services', 'Health Care': 'Healthcare', 'Consumer Discretionary': 'Consumer Cyclical', 'Consumer Staples': 'Consumer Defensive', 'Materials': 'Basic Materials'}

def _get(url: str, h: dict) -> dict:
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=20).read())

@lru_cache(maxsize=1)
def _ciks() -> dict:
    return {v['ticker']: int(v['cik_str']) for v in _get('https://www.sec.gov/files/company_tickers.json', UA_SEC).values()}

@lru_cache(maxsize=64)
def _hechos(ticker: str) -> dict | None:
    cik = _ciks().get(ticker.upper().replace('-', '.'), _ciks().get(ticker.upper()))
    return _get(f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json', UA_SEC) if cik else None

def _d(s: str) -> dt.date:
    return dt.date.fromisoformat(s)

class _SEC:
    FORMS = ('10-K', '10-Q', '10-K/A', '10-Q/A')

    def __init__(self, f: dict):
        self.g = f.get('facts', {}).get('us-gaap', {})
        self.dei = f.get('facts', {}).get('dei', {})
        self.nombre = f.get('entityName')

    def _vals(self, conceptos, unidad='USD'):
        mejor, fin = ([], '')
        for c in conceptos:
            v = [x for x in self.g.get(c, {}).get('units', {}).get(unidad, []) if x.get('form') in self.FORMS]
            if v and max((x['end'] for x in v)) > fin:
                mejor, fin = (v, max((x['end'] for x in v)))
        return mejor

    def anuales(self, conceptos, n=3, unidad='USD') -> list[tuple[dt.date, float]]:
        out = {}
        for x in self._vals(conceptos, unidad):
            if x.get('start') and 350 <= (_d(x['end']) - _d(x['start'])).days <= 380:
                out[_d(x['end'])] = float(x['val'])
        return sorted(out.items(), reverse=True)[:n]

    def ttm(self, conceptos, unidad='USD') -> tuple[float | None, dt.date | None]:
        an = self.anuales(conceptos, 1, unidad)
        if not an:
            return (None, None)
        fin_a, val_a = an[0]
        ytd = {}
        for x in self._vals(conceptos, unidad):
            if x.get('start'):
                s, e = (_d(x['start']), _d(x['end']))
                if 80 <= (e - s).days <= 290:
                    ytd[s, e] = float(x['val'])
        nuevos = [(s, e) for s, e in ytd if e > fin_a and abs((s - fin_a).days) <= 10]
        if not nuevos:
            return (val_a, fin_a)
        s, e = max(nuevos, key=lambda k: k[1])
        dur = (e - s).days
        prev = [k for k in ytd if abs((k[1] - (e - dt.timedelta(days=364))).days) <= 10 and abs((k[1] - k[0]).days - dur) <= 10]
        if not prev:
            return (val_a, fin_a)
        return (val_a + ytd[s, e] - ytd[prev[0]], e)

    def trimestres(self, conceptos) -> dict:
        q, nueve = ({}, {})
        for x in self._vals(conceptos):
            if x.get('start'):
                d = (_d(x['end']) - _d(x['start'])).days
                if 80 <= d <= 100:
                    q[_d(x['end'])] = float(x['val'])
                elif 260 <= d <= 285:
                    nueve[_d(x['end'])] = float(x['val'])
        for fin, val in self.anuales(conceptos, 4):
            n9 = [v for e, v in nueve.items() if 80 <= (fin - e).days <= 100]
            if fin not in q and n9:
                q[fin] = val - n9[0]
        return q

    def crecimiento_trimestral(self, conceptos) -> float | None:
        q = self.trimestres(conceptos)
        if not q:
            return None
        ult = max(q)
        ant = [v for e, v in q.items() if abs((e - (ult - dt.timedelta(days=364))).days) <= 10]
        return q[ult] / ant[0] - 1 if ant and ant[0] else None

    def acciones_diluidas(self) -> float | None:
        v = [x for x in self._vals(('WeightedAverageNumberOfDilutedSharesOutstanding',), 'shares') if x.get('start')]
        return float(max(v, key=lambda x: (x['end'], x['start']))['val']) if v else None

    def saldo(self, conceptos, fecha: dt.date | None=None) -> float | None:
        v = [x for x in self._vals(conceptos) if not x.get('start')]
        if fecha:
            v = [x for x in v if abs((_d(x['end']) - fecha).days) <= 10]
        return float(max(v, key=lambda x: x['end'])['val']) if v else None

    def ultimo_cierre(self) -> dt.date | None:
        v = [x for x in self._vals(('Assets',)) if not x.get('start')]
        return _d(max(v, key=lambda x: x['end'])['end']) if v else None

    def acciones(self) -> float | None:
        v = self.dei.get('EntityCommonStockSharesOutstanding', {}).get('units', {}).get('shares', [])
        if not v:
            return self.saldo_unidad(('CommonStockSharesOutstanding',), 'shares')
        ult = max((x['end'] for x in v))
        return float(sum({x.get('frame') or x['accn'] + str(i): x['val'] for i, x in enumerate(v) if x['end'] == ult}.values()))

    def saldo_unidad(self, conceptos, unidad):
        for c in conceptos:
            v = [x for x in self.g.get(c, {}).get('units', {}).get(unidad, []) if not x.get('start')]
            if v:
                return float(max(v, key=lambda x: x['end'])['val'])
        return None
ING = ('Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'SalesRevenueNet', 'RevenuesNetOfInterestExpense')
NETA = ('NetIncomeLoss', 'NetIncomeLossAvailableToCommonStockholdersBasic', 'ProfitLoss')
OCF = ('NetCashProvidedByUsedInOperatingActivities', 'NetCashProvidedByUsedInOperatingActivitiesContinuingOperations')
CAPEX = ('PaymentsToAcquirePropertyPlantAndEquipment', 'PaymentsToAcquireProductiveAssets')
OPER = ('OperatingIncomeLoss',)
AMORT = ('DepreciationDepletionAndAmortization', 'DepreciationAndAmortization', 'DepreciationAmortizationAndAccretionNet', 'DepreciationAmortizationAndOther', 'DepreciationDepletionAndAmortizationPropertyPlantAndEquipment')
BRUTO = ('GrossProfit',)
ACT, PAS = (('Assets',), ('Liabilities',))
PATR = ('StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest', 'StockholdersEquity')
AC, PC, RET = (('AssetsCurrent',), ('LiabilitiesCurrent',), ('RetainedEarningsAccumulatedDeficit',))
DLP = ('LongTermDebtNoncurrent', 'LongTermDebtAndCapitalLeaseObligations')
DCP = ('LongTermDebtCurrent', 'DebtCurrent')
DEUDA_TOT = ('LongTermDebt', 'DebtLongtermAndShorttermCombinedAmount')
DEUDA_CORTA = ('CommercialPaper', 'ShortTermBorrowings')
ALQUILER = ('OperatingLeaseLiability',)
ALQUILER_PARTES = (('OperatingLeaseLiabilityNoncurrent',), ('OperatingLeaseLiabilityCurrent',))
CAJA = ('CashAndCashEquivalentsAtCarryingValue', 'CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents')
INV_CP = ('ShortTermInvestments', 'MarketableSecuritiesCurrent', 'AvailableForSaleSecuritiesDebtSecuritiesCurrent')

def _sec(ticker: str) -> _SEC | None:
    try:
        f = _hechos(ticker)
    except Exception:
        return None
    s = _SEC(f) if f else None
    return s if s and s.anuales(ING + NETA, 1) else None

def _pasivos(s: _SEC, fecha=None):
    p = s.saldo(PAS, fecha)
    if p is None:
        a, e = (s.saldo(ACT, fecha), s.saldo(PATR, fecha))
        p = a - e if a is not None and e is not None else None
    return p

def estados(ticker: str) -> dict | None:
    s = _sec(ticker)
    if not s:
        return None
    out: dict = {}
    ing = s.anuales(ING, 3)
    if ing:
        out['ingresos'] = [v for _, v in ing]
    a, p = (s.saldo(ACT), _pasivos(s))
    if a is not None and p is not None:
        out['activos'], out['pasivos'] = (a, p)
    cx = s.anuales(CAPEX, 2)
    if cx:
        out['capex'] = abs(cx[0][1])
        if len(cx) > 1:
            out['capex_prev'] = abs(cx[1][1])
    cierres = [e for e, _ in s.anuales(ING + NETA, 2)]

    def dos(fn):
        return [v for v in (fn(c) for c in cierres) if v is not None]
    anual_d = lambda conc: [v for _, v in s.anuales(conc, 2)]
    out['anual'] = {'capital_trabajo': dos(lambda c: s.saldo(AC, c) - s.saldo(PC, c) if s.saldo(AC, c) is not None and s.saldo(PC, c) is not None else None), 'ganancias_retenidas': dos(lambda c: s.saldo(RET, c)), 'activos_tot': dos(lambda c: s.saldo(ACT, c)), 'pasivos_tot': dos(lambda c: _pasivos(s, c)), 'activo_corr': dos(lambda c: s.saldo(AC, c)), 'pasivo_corr': dos(lambda c: s.saldo(PC, c)), 'deuda_lp': dos(lambda c: s.saldo(DLP, c)), 'acciones': [x for x in [s.acciones()] if x], 'ebit': anual_d(OPER), 'ventas': anual_d(ING), 'bruto': anual_d(BRUTO), 'neta': anual_d(NETA), 'caja_op': anual_d(OCF)}
    return out if out.get('ingresos') or out.get('activos') else None

@lru_cache(maxsize=64)
def _nasdaq(ticker: str) -> dict:
    out: dict = {}
    t = ticker.upper().replace('-', '.')
    try:
        rows = _get(f'https://api.nasdaq.com/api/analyst/{t}/earnings-forecast', UA_NQ)['data']['yearlyForecast']['rows']
        if len(rows) > 1:
            r = rows[1]
            out['bpa_fut'] = {'bajo': r.get('lowEPSForecast'), 'medio': r.get('consensusEPSForecast'), 'alto': r.get('highEPSForecast'), 'analistas': r.get('noOfEstimates'), 'metodo': None}
    except Exception:
        pass
    try:
        c = _get(f'https://api.nasdaq.com/api/analyst/{t}/targetprice', UA_NQ)['data']['consensusOverview']
        n = (c.get('buy') or 0) + (c.get('hold') or 0) + (c.get('sell') or 0)
        out['objetivo'] = c.get('priceTarget')
        if n:
            m = ((c.get('buy') or 0) * 1.2 + (c.get('hold') or 0) * 3 + (c.get('sell') or 0) * 4.8) / n
            out.update(analistas=n, rec_media=round(m, 2), rec='buy' if m <= 2.5 else 'sell' if m >= 3.5 else 'hold')
    except Exception:
        pass
    return out

def calidad(ticker: str) -> dict | None:
    s = _sec(ticker)
    out: dict = {}
    if s:
        ni, e = s.ttm(NETA)
        o, _ = s.ttm(OCF)
        k, _ = s.ttm(CAPEX)
        if ni is not None:
            out.update(ni4=ni, hasta=e.isoformat())
        if o is not None and k is not None:
            out.update(ocf4=o, capex4=-abs(k))
    nq = _nasdaq(ticker)
    if nq.get('bpa_fut'):
        out['bpa_fut'] = nq['bpa_fut']
    return out or None

def _sector(ticker: str) -> str | None:
    try:
        import pandas as pd
        u = pd.read_csv(RAIZ / 'data' / 'universo_sp500.csv')
        g = dict(zip(u['ticker'], u['sector'])).get(ticker)
        return GICS_A_YAHOO.get(g, g) if g else None
    except Exception:
        return None

def info(ticker: str, precio: float | None) -> dict | None:
    s = _sec(ticker)
    if not s or not precio:
        return None
    nq = _nasdaq(ticker)
    acc = max((x for x in (s.acciones(), s.acciones_diluidas(), 0) if x is not None)) or None
    ni, _ = s.ttm(NETA)
    ing, _ = s.ttm(ING)
    o, _ = s.ttm(OCF)
    k, _ = s.ttm(CAPEX)
    op_, _ = s.ttm(OPER)
    am, _ = s.ttm(AMORT)
    bpa = s.ttm(('EarningsPerShareDiluted',), 'USD/shares')[0]
    fwd = (nq.get('bpa_fut') or {}).get('medio')
    dlp, dcp = (s.saldo(DLP), s.saldo(DCP))
    tot = s.saldo(DEUDA_TOT)
    deuda = tot if tot is not None else (dlp or 0) + (dcp or 0) if dlp is not None or dcp is not None else None
    if deuda is not None:
        corta = s.saldo(DEUDA_CORTA) or 0
        alq = s.saldo(ALQUILER)
        if alq is None:
            alq = sum((x for x in (s.saldo(ALQUILER_PARTES[0]), s.saldo(ALQUILER_PARTES[1])) if x is not None))
        deuda += corta + (alq or 0)
    caja, inv = (s.saldo(CAJA), s.saldo(INV_CP))
    ac, pc, patr = (s.saldo(AC), s.saldo(PC), s.saldo(('StockholdersEquity',)))
    sector = _sector(ticker)
    return {'longName': s.nombre, 'sector': sector, 'quoteType': 'EQUITY', 'marketCap': precio * acc if acc else None, 'forwardEps': fwd, 'forwardPE': precio / fwd if fwd and fwd > 0 else None, 'trailingEps': bpa, 'trailingPE': precio / bpa if bpa and bpa > 0 else None, 'revenueGrowth': s.crecimiento_trimestral(ING), 'earningsGrowth': None, 'netIncomeToCommon': ni, 'operatingCashflow': o, 'freeCashflow': o - abs(k) if o is not None and k is not None else None, 'profitMargins': ni / ing if ni is not None and ing else None, 'totalDebt': deuda, 'ebitda': op_ + am if op_ is not None and am is not None else None, 'totalCash': (caja or 0) + (inv or 0) if caja is not None else None, 'currentRatio': ac / pc if ac and pc else None, 'bookValue': patr / acc if patr is not None and acc else None, 'debtToEquity': deuda / patr * 100 if patr and patr > 0 and deuda else None, 'targetMeanPrice': nq.get('objetivo'), 'numberOfAnalystOpinions': nq.get('analistas'), 'recommendationMean': nq.get('rec_media'), 'recommendationKey': nq.get('rec'), 'dividendYield': None, 'beta': None}
