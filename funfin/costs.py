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
