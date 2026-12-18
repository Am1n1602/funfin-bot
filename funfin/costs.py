"""Zerodha cash-market cost model (NSE), as published on zerodha.com/charges, Dec 2026.

Every backtest fill goes through ``ZerodhaCosts.charges``; slippage is applied to the
fill price separately by the backtester. Rates are fractions of turnover.

Sources (checked 15 Dec 2026):
* https://zerodha.com/charges  (equity delivery: ₹0 brokerage, STT 0.1% buy and sell,
  NSE txn 0.00307%, SEBI ₹10/crore, stamp 0.015% buy, GST 18% on brokerage+SEBI+txn,
  DP ₹15.34 per scrip per sell day incl. GST)
* https://support.zerodha.com/category/account-opening/charges-at-zerodha/articles/stt-etfs
  (equity ETFs: STT 0.001% on sell for delivery, none on buy; none on gold/liquid/gilt ETFs)
"""

from __future__ import annotations

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class ZerodhaCosts:
    brokerage_rate: float = 0.0          # delivery is free
    brokerage_cap: float = 20.0          # per order, used for intraday profiles
    stt_buy: float = 0.001
    stt_sell: float = 0.001
    exchange_txn: float = 0.0000307      # NSE
    sebi_fee: float = 10 / 1e7           # ₹10 per crore
    stamp_buy: float = 0.00015
    gst: float = 0.18
    dp_charge_per_sell: float = 15.34    # per scrip per day, delivery sells only

    def brokerage(self, turnover: float) -> float:
        if self.brokerage_rate == 0:
            return 0.0
        return min(turnover * self.brokerage_rate, self.brokerage_cap)

    def charges(self, side: str, turnover: float) -> float:
        """Total rupee charges for one order of ``turnover`` rupees on ``side`` ('buy'/'sell')."""
        if turnover <= 0:
            return 0.0
        brk = self.brokerage(turnover)
        txn = turnover * self.exchange_txn
        sebi = turnover * self.sebi_fee
        gst = (brk + txn + sebi) * self.gst
        if side == "buy":
            stt = turnover * self.stt_buy
            stamp = turnover * self.stamp_buy
            dp = 0.0
        elif side == "sell":
            stt = turnover * self.stt_sell
            stamp = 0.0
            dp = self.dp_charge_per_sell
        else:
            raise ValueError(side)
        return brk + txn + sebi + gst + stt + stamp + dp

    def scaled(self, k: float) -> "ZerodhaCosts":
        """All charges multiplied by k (for the 'double the costs' stress test)."""
        return replace(
            self,
            brokerage_rate=self.brokerage_rate * k,
            brokerage_cap=self.brokerage_cap * k,
            stt_buy=self.stt_buy * k,
            stt_sell=self.stt_sell * k,
            exchange_txn=self.exchange_txn * k,
            sebi_fee=self.sebi_fee * k,
            stamp_buy=self.stamp_buy * k,
            dp_charge_per_sell=self.dp_charge_per_sell * k,
        )


EQUITY_DELIVERY = ZerodhaCosts()
EQUITY_ETF_DELIVERY = ZerodhaCosts(stt_buy=0.0, stt_sell=0.00001)
EQUITY_INTRADAY = ZerodhaCosts(
    brokerage_rate=0.0003, stt_buy=0.0, stt_sell=0.00025,
    stamp_buy=0.00003, dp_charge_per_sell=0.0,
)


# --------------------------------------------------------------------------- MTF
@dataclass(frozen=True)
class MTFTerms:
    """Zerodha Margin Trading Facility (MTF) terms, from support.zerodha.com (checked 18 Dec 2026).

    * Interest: 0.04% per day (₹40 per lakh, ~14.6%/yr simple) on the funded amount, from T+1
      until the day the stock is sold. Zerodha's own example charges 10 days for a 10-day hold,
      so we count calendar days between buy and sell (weekends and holidays included).
    * Brokerage: ₹20 or 0.3% per executed MTF order, whichever is lower (+18% GST). Delivery
      (CNC) stays free, so only the MTF leg of a position pays it.
    * Pledge ₹15 + GST once per stock per buy day; unpledge ₹15 + GST per stock per buy day when
      sold. STT, stamp, exchange and DP charges are the same as delivery.
    * Margin per stock: VaR + 3x ELM (F&O stocks) or VaR + 5x ELM (others), so roughly 2-5x on
      Nifty 500 names. Only cash counts as margin (no pledged collateral). Zerodha squares off
      (₹50 + GST per order) when the account goes negative.
    * Funded amount = purchase value minus margin, whatever spare cash sits in the account, so a
      sensible order splits into a CNC leg paid in cash plus an MTF leg for the shortfall. The
      backtester models exactly that: it borrows only the shortfall.
    """

    daily_rate: float = 0.0004
    brokerage_rate: float = 0.003
    brokerage_cap: float = 20.0
    pledge_fee: float = 15.0
    unpledge_fee: float = 15.0
    squareoff_fee: float = 50.0
    gst: float = 0.18
    max_stock_leverage: float = 3.0   # forced square-off if gross exposure / equity exceeds this

    def order_fee(self, turnover: float, side: str) -> float:
        """MTF-only fees on one order's MTF leg (on top of delivery charges)."""
        brk = min(turnover * self.brokerage_rate, self.brokerage_cap)
        pl = self.pledge_fee if side == "buy" else self.unpledge_fee
        return (brk + pl) * (1 + self.gst)


ZERODHA_MTF = MTFTerms()
