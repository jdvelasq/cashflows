"""Regression tests for cash flows, rates and valuation."""
import unittest

import numpy as np

import cashflows as c


def series(values, freq='A'):
    return c.cashflow(values, start='2020', freq=freq)

class CashTests(unittest.TestCase):
    def check(self, actual, expected):
        np.testing.assert_allclose(actual,expected,atol=1e-6,rtol=1e-10)

    def test_grace(self):
        s = c.fixed_rate_loan(210000,10,2,'2020',grace=1)
        # One interest-only year. Two payments discounted to the grace date.
        p = 210000 / (1/1.1 + 1/1.1**2)
        self.check([*s.Tot_Payment.iloc[1:],s.End_Ppal_Amount.iloc[-1]], [21000,p,p,0])

    def test_balloon(self):
        s = c.fixed_rate_loan(100000,12,12,'2020',freq='M',
                              balloonpmt=series([0]*12+[60000],'M'))
        p = (100000-60000/1.01**12) / sum(1/1.01**k for k in range(1,13))
        self.check([s.Tot_Payment.iloc[1],s.Tot_Payment.iloc[-1]], [p,60000+p])

    def test_initial(self):
        s = c.fixed_ppal_loan(100000, series([10]*3), prepmt=series([20000,0,0]))
        self.check([s.End_Ppal_Amount.iloc[0],s.tocashflow().iloc[0],
                    s.Ppal_Payment.sum()], [80000,80000,100000])

    def test_buydown(self):
        s = c.buydown_loan(210000, series([10]*3), prepmt=series([0,100000,0]))
        # Year one: scheduled 121000 and optional 100000 leaves 10000.
        # Use a second scenario paying off the entire remaining balance early.
        self.check([s.End_Ppal_Amount.iloc[1],s.Tot_Payment.iloc[2]],[10000,11000])
        s = c.buydown_loan(210000, series([10]*3), prepmt=series([0,120000,0]))
        self.check([s.End_Ppal_Amount.iloc[1],s.Int_Payment.iloc[2],
                    s.Tot_Payment.iloc[2]],[0,0,0])

    def test_reuse_prepayment(self):
        extra = series([0,60000,0])
        def run():
            return c.fixed_ppal_loan(100000,series([10]*3),prepmt=extra).Int_Payment.sum()
        self.check([run(),run()],[10000,10000])

    def test_reuse_withdrawal(self):
        request = series([0,-80000])
        def run(b):
            return c.savings(request,series([0,0]),initbal=b).Ending_Balance.iloc[-1]
        self.check([run(50000),run(100000)],[0,20000])

    def test_coupon(self):
        s = c.bond(face_value=[100000,200000],coupon_rate=5,num_coupons=10,ytm=5)
        self.check([s.Coupon_Value.iloc[1],s.Value.iloc[1]],[10000,200000])

    def test_salvage(self):
        s = c.depreciation_db(series([100000,0]),series([2,0]),series([20,0]),
                              factor=2,convert_to_sl=False)
        self.check([s.End_Book.iloc[-1],s.Accum_Depr.iloc[-1]],[20000,80000])

    def test_equivalent(self):
        self.check(c.equivalent_rate(erate=series([12]*5,'Q')),12)
        self.check(c.equivalent_rate(erate=series([0,0,21],'Q')),10)

    def test_periods(self):
        # 100 * 1.10 = 110. Exactly one instalment, no remaining debt.
        result = c.amortize(pval=100,fval=0,nrate=10,pmt=-110)
        self.check(result[-1],[100,0])

    def test_controls(self):
        for freq, count in [('A',1),('Q',4),('M',12)]:
            for pct in (3,8,15):
                for n in (2,5,12):
                    s = c.fixed_rate_loan(150000,pct,n,'2020',freq=freq)
                    r = pct/100/count
                    self.assertAlmostEqual(s.Tot_Payment.iloc[1],150000/sum(
                        (1+r)**(-t) for t in range(1,n+1)),places=5)
                    self.assertAlmostEqual(s.End_Ppal_Amount.iloc[-1],0,places=5)
        s=c.bond(face_value=[100000,200000],coupon_value=5000,num_coupons=10,ytm=5)
        self.check(list(s.Coupon_Value),[5000,5000])
        self.check(c.to_discount_factor(prate=series([10]*3),base_date=1),[1.1,1,1/1.1])

if __name__ == '__main__':
    unittest.main(verbosity=2)
