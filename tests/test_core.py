import os
import re
import sys
import unittest
from datetime import date, datetime, timedelta
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from lobang import deals as D
from lobang import fetch as F
from lobang.classify import NOT_FREE, Lexicon, classify, extract_validity, fold
from lobang.textutil import SGT, iso

LEX = Lexicon.load(os.path.join(ROOT, "config", "merchants.yml"))
REF = date(2026, 10, 3)   # a Saturday


def cls(title, summary="", fnb_only=False, sg_source=True, publisher="X", scope="mixed"):
    return classify({"title": title, "summary": summary, "fnb_only": fnb_only, "sg_source": sg_source,
                     "publisher": publisher, "scope": scope}, LEX, REF)


class LiveRegressions(unittest.TestCase):
    """Each case is a real headline from the 2026-10-03 audit of 29 live sources."""

    def test_gnews_foreign_opening_dropped(self):
        self.assertIsNone(cls("Seattle's New Restaurant Openings", sg_source=False, publisher="Eater Seattle"))
        self.assertIsNone(cls("Chick-fil-A Announces New Spokane Restaurant, Opening Oct. 8",
                              sg_source=False, publisher="QSR Magazine"))

    def test_gnews_sg_publisher_kept(self):
        c = cls("Viral Japanese bakery I'm Donut? to open outlet", sg_source=False, publisher="Mothership.sg")
        self.assertEqual(c["kind"], "opening")

    def test_foreign_place_dropped_even_from_sg_publisher(self):
        self.assertIsNone(cls("Horizon Mall Opens In JB With 13 F&B Brands"))
        self.assertIsNone(cls("15 New JB Cafes To Visit In 2026: Free Boardgames And More"))

    def test_foreign_city_as_origin_kept(self):
        self.assertIsNotNone(cls("Famous Tokyo bakery opens first outlet in Singapore"))

    def test_excerpt_landmark_is_not_the_merchant(self):
        c = cls("Japanese Hamburg Chain Opens First SG Outlet In CBD", "Near Lau Pa Sat in Raffles Place",
                fnb_only=True)
        self.assertEqual(c["merchants"], [])

    def test_menu_debut_is_not_first_in_sg(self):
        c = cls("Starbucks Singapore Debuts Protein Cold Foam For Coffee And Matcha Drinks")
        self.assertTrue(c is None or "first-in-sg" not in c["tags"])

    def test_non_food_product_vetoed_even_from_food_only_source(self):
        for t in ("6 Best Bedsheet Brands in Singapore (2026): Queen Sheet Prices and Promos Compared",
                  "The Brick Shop LEGO October Special: Free Astro Bot at $215, 25% Off Helicarrier, 1-31 Oct 2026",
                  "ION Orchard Live the Race (1-12 Oct 2026): Free F1 Driver Appearances, VCARB Show Car, Simulator",
                  "FISH & CHIPS + $3 SOCKS?! THAT ESCALATED QUICKLY",
                  "Museum of Ice Cream F1 Deal: Show Your Race Ticket for 35% Off Anytime Tickets",
                  "Kris+ Birthday Bash: Boosted miles, 50% off deals & more",
                  "SG Kiasu Foodies [Discounts/Promos] pinned a photo"):
            self.assertIsNone(cls(t, fnb_only=True), t)

    def test_misslobang_food_dish_headlines_still_count(self):
        # misslobang_food lost fnb_only, so these need dish words in FNB.
        for t in ("Morganfield's $14 Anniversary Specials: Baby Back Ribs, Rib Sandwich, Riblets and a Pitcher at $14 Each",
                  "Penang Culture's Big Boss Birthday: Four New Dishes at $8.80++ Each, 1-31 Oct 2026",
                  "The Soup Expert Buy 1 Get 1 Free Claypots at Suntec City: $40 Nett Spend, Till 31 Oct 2026"):
            self.assertIsNotNone(cls(t), t)

    def test_tea_museum_opening_is_not_vetoed(self):
        self.assertIsNotNone(cls("TWG Tea opens 24-hour Tea Gallery with tea museum at Changi Airport T3"))

    def test_receivership_is_not_an_opening(self):
        self.assertIsNone(cls("Crystal Jade restaurants in S'pore remain open as holding companies placed under receivership"))

    def test_just_dollar_price(self):
        c = cls("108 Matcha Saro S'pore Selling Two Soft Serves for Just $6.99 (U.P. $10) until 7 Oct 2026")
        self.assertEqual((c["kind"], c["valid_until"]), ("promo", "2026-10-07"))

    def test_price_point_promo(self):
        c = cls("KFC S'pore Most Anticipated Chicken Tuesday Returns at $10.95 on Tuesdays till 10 Nov 2026")
        self.assertEqual(c["kind"], "promo")

    def test_deal_channel_price_post(self):
        self.assertEqual(cls("$9++ BAR BITES?! AFTER-WORK PLANS = SORTED", fnb_only=True, scope="promo")["kind"], "promo")

    def test_daniel_new_outlet(self):
        c = cls("Noci Bakehouse - NEW Orchard Gateway Outlet With Exclusive Panuozzo", fnb_only=True)
        self.assertEqual(c["kind"], "opening")

    def test_first_international_foray(self):
        c = cls("OJEJE At Raffles City | Seoul's Tonkatsu & Udon Restaurant First International Foray In Singapore")
        self.assertIn("first-in-sg", c["tags"])
        self.assertEqual(c["origin"], "Korea")

    def test_and_range(self):
        c = cls("PlayMade 1-for-1 Reopening Special: 5 Drinks From $2.10 a Cup, 2 & 3 October Only")
        self.assertEqual((c["valid_from"], c["valid_until"]), ("2026-10-02", "2026-10-03"))

    def test_opening_date_is_a_start_not_an_end(self):
        c = cls("Sushiro Opens at Hougang Mall on October 5 with 1-FOR-1 Sushi Deals")
        self.assertEqual((c["valid_from"], c["valid_until"]), ("2026-10-05", None))

    def test_hawker_closures_dropped(self):
        self.assertIsNone(cls("October hawker centre closures to take note of", fnb_only=True))


class SearchWords(unittest.TestCase):
    """The page reads "free" in a search the way the classifier reads it in a headline."""

    def test_not_free_words_match_the_classifier(self):
        with open(os.path.join(ROOT, "public", "app.js"), encoding="utf-8") as fh:
            page = re.search(r"NOT_FREE_ASK = /\(([a-z|]+)\)", fh.read()).group(1)
        self.assertEqual(page, re.search(r"\(\?:([a-z|]+)\)", NOT_FREE.pattern).group(1))


class Classify(unittest.TestCase):
    def test_one_for_one_with_end_date(self):
        c = cls("McDonald's 1-for-1 McSpicy via app till 12 Oct 2026")
        self.assertEqual(c["kind"], "promo")
        self.assertEqual(c["merchants"], ["McDonald's"])
        self.assertIn("1-for-1", c["tags"])
        self.assertIn("app-only", c["tags"])
        self.assertEqual(c["valid_until"], "2026-10-12")

    def test_pct_and_same_month_range(self):
        c = cls("Starbucks: 50% off second handcrafted drink (3 - 5 Oct)")
        self.assertEqual(c["pct"], 50)
        self.assertEqual((c["valid_from"], c["valid_until"]), ("2026-10-03", "2026-10-05"))

    def test_dollar_off_is_not_a_cheap_price(self):
        # "$10 off" once read as a $1 price.
        c = cls("KFC $10 off delivery orders above $40 this weekend")
        self.assertNotIn("cheap", c["tags"])
        self.assertEqual(c["valid_until"], "2026-10-04")   # Sunday after a Saturday

    def test_cheap_price(self):
        self.assertIn("cheap", cls("Ya Kun kaya toast set at $4.90 for members from 6 Oct")["tags"])

    def test_overseas_first_outlet(self):
        c = cls("Famous Tokyo bakery opens first outlet in Singapore at ION Orchard")
        self.assertEqual(c["kind"], "opening")
        self.assertEqual(c["origin"], "Japan")
        self.assertIn("first-in-sg", c["tags"])

    def test_menu_launch_is_not_an_opening(self):
        self.assertIsNone(cls("Chagee launches new oolong series"))

    def test_non_fnb_sale_dropped(self):
        self.assertIsNone(cls("Shopee 10.10 sale: up to 90% off electronics"))

    def test_supermarket_household_sale_dropped(self):
        # Live Hot #3 and #10 on 2026-10-08, both from food-only sources.
        self.assertIsNone(cls("FairPrice Cleaning Sale: 1-for-1 & Up to 55% Off Deals Till 14 Oct 2026",
                              "Save on laundry, disinfecting and home-cleaning essentials", fnb_only=True))
        self.assertIsNone(cls("Sheng Siong's 2-Week Special (2 to 15 Oct 2026): Five Buy 1 Free 1 Lines Including "
                              "Pantene and Persil, Hoegaarden at $2.55 a Bottle, and the Fruit Page Ends Thu 8 Oct",
                              fnb_only=True))
        self.assertIsNone(cls("NTUC FairPrice 1-for-1 detergent and tissue deals", fnb_only=True))

    def test_supermarket_food_sale_kept(self):
        for t in ("Sheng Siong Buy 1 Get 1 Free Deals, $1 Snacks & Up To 50% Off Till 12 Oct 2026",
                  "FairPrice 30 Eggs at S$4.95 & 1kg Frozen Chicken at S$2.50 Until 31 Dec 2026",
                  "Fab deals: KFC 1-for-1 Zinger till 10 Oct"):
            self.assertIsNotNone(cls(t, fnb_only=True), t)

    def test_under_five_tag_reads_prices_not_amounts(self):
        # "$3.80," is a price; "$3b" and "S$1,000" are amounts (live audit 2026-10-08).
        self.assertIn("cheap", cls("Old Chang Kee's Mochi'O Is $3.80, or 2 for $6.80, at All Outlets", fnb_only=True)["tags"])
        self.assertNotIn("cheap", cls("Sushi Express Big Eater Challenge: Free Meal, Up to S$1,000 Cash", fnb_only=True)["tags"])
        self.assertIsNone(cls("Hawker goes viral with Rolls-Royce linked to $3b money laundering probe"))

    def test_hyphenated_buy_one_get_one_is_read_from_the_headline(self):
        c = cls("Mr Bean Buy-1-Get-1-FREE Almost ALL Soy Drinks One-Day Treat on 4 Oct 2026", fnb_only=True)
        self.assertIn("1-for-1", c["tags"])

    def test_excerpt_strong_signal_tags_but_does_not_decide(self):
        # The excerpt's free cookie must not turn an opening into a promo. Its 20% off may tag the card,
        # but "free" is the headline's word only: an excerpt's side perk is not a Free deal (2026-10-18).
        c = cls("Elijah Pies Opens Its Joo Chiat Flagship on 12 Sept 2026", "a free cookie and 20% off every pie",
                fnb_only=True)
        self.assertEqual(c["kind"], "opening")
        self.assertIn("pct-off", c["tags"])
        self.assertNotIn("free", c["tags"])

    def test_telegram_body_free_still_tags(self):
        # A Telegram post's title is just its first line; the body is the post.
        c = classify({"title": "🍣 Sushiro 🍣", "summary": "Free tamago sushi with every $30 spend, today only",
                      "fnb_only": True, "post_body": True, "sg_source": True, "publisher": "X", "scope": "promo"},
                     LEX, REF)
        self.assertIn("free", c["tags"])

    def test_food_words_in_excerpt_alone_do_not_make_fnb(self):
        self.assertIsNone(cls("Uniqlo 20% off all jeans", "Grab a coffee after shopping"))

    def test_fnb_only_publisher_trusts_its_excerpt(self):
        c = cls("10 new openings this October", "cafes and bakeries", fnb_only=True)
        self.assertEqual(c["kind"], "opening")

    def test_gluten_free_is_not_free(self):
        c = cls("Gluten-free bakery 20% off sourdough")
        self.assertNotIn("free", c["tags"])

    def test_closure_dropped_but_closing_sale_kept(self):
        self.assertIsNone(cls("Popular hawker stall closes for good after 40 years"))
        self.assertEqual(cls("Bakery closing down sale: 50% off all bread")["kind"], "promo")

    def test_ends_today(self):
        self.assertEqual(cls("LiHO free cheese foam topping today only")["valid_until"], "2026-10-03")

    def test_card_tag_suppresses_member(self):
        c = cls("DBS cardmembers enjoy 1-for-1 buffet at Carousel till 30 Nov")
        self.assertIn("card", c["tags"])
        self.assertNotIn("member", c["tags"])
        self.assertEqual(c["category"], "buffet")

    def test_apostrophe_optional_and_accents(self):
        self.assertEqual(cls("McDonalds free fries")["merchants"], ["McDonald's"])

    def test_macs_is_not_mcdonalds(self):
        c = cls("Apple Macs 10% off, free coffee at launch")
        self.assertNotIn("McDonald's", c["merchants"])


class Validity(unittest.TestCase):
    def v(self, s):
        a, b = extract_validity(fold(s), REF)
        return (a.isoformat() if a else None, b.isoformat() if b else None)

    def test_cross_month_range(self):
        self.assertEqual(self.v("28 Sep - 5 Oct 2026"), ("2026-09-28", "2026-10-05"))

    def test_month_first(self):
        self.assertEqual(self.v("valid until October 31, 2026"), (None, "2026-10-31"))

    def test_year_rollover(self):
        # Published in Oct, "till 15 Jan" means next January.
        self.assertEqual(self.v("till 15 Jan"), (None, "2027-01-15"))

    def test_recent_past_stays_this_year(self):
        self.assertEqual(self.v("until 30 Sep"), (None, "2026-09-30"))

    def test_weekday_in_range(self):
        self.assertEqual(self.v("from 6 Oct to Sun 12 Oct"), ("2026-10-06", "2026-10-12"))

    def test_today_only_with_stated_date(self):
        # Miss Lobang cards have no publish date, so "today" alone would mean the fetch day.
        self.assertEqual(self.v("mr bean 1-for-1 today only, sunday 20 september 2026"),
                         (None, "2026-09-20"))

    def test_date_only(self):
        self.assertEqual(self.v("teachers' day treats, 4 sep 2026 only: free half dozen"),
                         ("2026-09-04", "2026-09-04"))

    def test_none(self):
        self.assertEqual(self.v("great food"), (None, None))

    def test_price_is_not_a_date(self):
        self.assertEqual(self.v("$12 set lunch"), (None, None))


def item(i, title, publisher, when, tier="deals", summary=""):
    it = {"id": "i%d" % i, "title": title, "publisher": publisher, "tier": tier, "url": "https://x/%d" % i,
          "sg_source": True, "scope": "mixed", "fnb_only": True,
          "summary": summary, "published": iso(when), "fetched": iso(when)}
    it["cls"] = classify(it, LEX, when.date())
    return it


T0 = datetime(2026, 10, 3, 9, 0, tzinfo=SGT)


class Cluster(unittest.TestCase):
    def test_same_promo_two_publishers_merge(self):
        deals = D.assign([
            item(1, "McDonald's 1-for-1 McSpicy till 12 Oct", "SingPromos", T0),
            item(2, "McDonald's: 1-for-1 McSpicy deal via app (till 12 Oct)", "Great Deals", T0),
        ], [])
        self.assertEqual(len(deals), 1)
        self.assertEqual(deals[0]["publishers"], 2)

    def test_same_chain_different_promos_split(self):
        deals = D.assign([
            item(1, "McDonald's 1-for-1 McSpicy till 12 Oct", "SingPromos", T0),
            item(2, "McDonald's free medium fries with any purchase on Friday", "SingPromos", T0),
        ], [])
        self.assertEqual(len(deals), 2)

    def test_different_periods_split(self):
        deals = D.assign([
            item(1, "Starbucks 1-for-1 Frappuccino till 5 Oct", "A", T0),
            item(2, "Starbucks 1-for-1 Frappuccino till 20 Oct", "B", T0),
        ], [])
        self.assertEqual(len(deals), 2)

    def test_same_publisher_counted_once(self):
        deals = D.assign([
            item(1, "KFC 1-for-1 Zinger till 10 Oct", "Mothership.sg", T0),
            item(2, "KFC 1-for-1 Zinger burger till 10 Oct", "mothership", T0),
        ], [])
        self.assertEqual(deals[0]["publishers"], 1)

    def test_unknown_brand_opening_merges_across_wordings(self):
        deals = D.assign([
            item(1, "Seoul tonkatsu and udon chain Gyeonggi opens first overseas outlet at Raffles City", "A", T0),
            item(2, "Seoul's famous tonkatsu spot Gyeonggi lands in Singapore", "B", T0),
        ], [])
        self.assertEqual(len(deals), 1)

    def test_unknown_brands_do_not_merge(self):
        deals = D.assign([
            item(1, "Dolpan Hwajoo Korean restaurant opens at Tanjong Pagar", "A", T0),
            item(2, "Soft Order hidden Henderson cafe opens with shio pan", "B", T0),
        ], [])
        self.assertEqual(len(deals), 2)

    def test_prune_applies_todays_rules_to_stored_members(self):
        # Stored at ingest as a promo (an old rule); today's rules say opening. The card must follow.
        it = item(1, "21-year-old Japanese handcrafted hamburg chain lands at Lau Pa Sat", "A", T0)
        stale = dict(it["cls"], kind="promo", tags=["cheap"])
        it["cls"] = stale
        gone = item(2, "KFC 1-for-1 Zinger till 10 Oct", "B", T0)
        deals = D.assign([it], []) + D.assign([gone], [])
        self.assertEqual(deals[0]["kind"], "promo")

        def today(m):
            return None if m["id"] == "i2" else classify(m, LEX, T0.date())

        deals = D.prune(deals, today)
        self.assertEqual(len(deals), 1, "a deal whose only member now drops is removed")
        self.assertEqual(deals[0]["kind"], "opening")
        self.assertNotIn("cheap", deals[0]["tags"])
        self.assertEqual(deals[0]["members"][0]["cls"]["kind"], "opening")

    def test_deterministic_ids(self):
        a = D.assign([item(1, "LiHO free topping today only", "A", T0)], [])
        b = D.assign([item(1, "LiHO free topping today only", "A", T0)], [])
        self.assertEqual(a[0]["id"], b[0]["id"])


class Score(unittest.TestCase):
    def deal(self, title, when=T0, n=1):
        items = [item(i, title, "P%d" % i, when) for i in range(n)]
        return D.assign(items, [])[0]

    def test_corroboration_raises_score(self):
        self.assertGreater(D.score(self.deal("KFC 1-for-1 Zinger", n=3), REF),
                           D.score(self.deal("KFC 1-for-1 Zinger", n=1), REF))

    def test_age_decays(self):
        old = self.deal("KFC 1-for-1 Zinger", when=datetime(2026, 9, 22, 9, tzinfo=SGT))
        self.assertLess(D.score(old, REF), D.score(self.deal("KFC 1-for-1 Zinger"), REF))

    def test_bounds(self):
        s = D.score(self.deal("McDonald's 1-for-1 free fries 50% off $1 bundle today only", n=5), REF)
        self.assertTrue(0 <= s <= 100)

    def test_expired_not_live(self):
        d = self.deal("KFC 1-for-1 Zinger till 2 Oct")
        self.assertFalse(D.is_live(d, REF))

    def test_undated_promo_lapses(self):
        d = self.deal("KFC 1-for-1 Zinger", when=datetime(2026, 9, 1, 9, tzinfo=SGT))
        self.assertFalse(D.is_live(d, REF))

    def test_standing_offer_live_while_listed(self):
        d = self.deal("Din Tai Fung 1-for-1 xiao long bao for DBS cards", when=datetime(2026, 8, 1, 9, tzinfo=SGT))
        self.assertFalse(D.is_live(d, REF))
        d["last_listed"] = iso(datetime(2026, 10, 2, 9, tzinfo=SGT))   # one missed fetch: still live
        self.assertTrue(D.is_live(d, REF))
        d["last_listed"] = iso(datetime(2026, 9, 28, 9, tzinfo=SGT))   # dropped off the page
        self.assertFalse(D.is_live(d, REF))

    def test_hot_rank_puts_fresh_coverage_first(self):
        # Audit 2026-10-08: a 79-score opening last covered 4.5 days ago sat above a 64-score
        # deal posted that morning, so a daily reader saw the same top cards all week.
        now = datetime(2026, 10, 8, 8, tzinfo=SGT)
        old = {"id": "a", "score": 79, "last_seen": iso(now - timedelta(days=4.5))}
        new = {"id": "b", "score": 64, "last_seen": iso(now - timedelta(hours=14))}
        self.assertGreater(D.hot_rank(new, now), D.hot_rank(old, now))

    def test_hot_rank_keeps_strength_within_a_day(self):
        now = datetime(2026, 10, 8, 8, tzinfo=SGT)
        weak = {"id": "a", "score": 40, "last_seen": iso(now - timedelta(hours=1))}
        strong = {"id": "b", "score": 72, "last_seen": iso(now - timedelta(hours=20))}
        self.assertGreater(D.hot_rank(strong, now), D.hot_rank(weak, now))

    # Devil's-advocate review 2026-10-21: 54 of 142 live promos had no end date and no new post
    # for 7+ days (HEYTEA 1-for-1 last seen 14 Oct), shown exactly like a deal posted that morning.
    def test_undated_promo_unseen_5_days_is_unconfirmed(self):
        d = self.deal("KFC 1-for-1 Zinger", when=T0 - timedelta(days=5))
        self.assertTrue(D.public(d, REF).get("unconfirmed"))

    def test_undated_promo_seen_4_days_ago_is_not_flagged(self):
        d = self.deal("KFC 1-for-1 Zinger", when=T0 - timedelta(days=4))
        self.assertNotIn("unconfirmed", D.public(d, REF))

    def test_dated_promo_never_unconfirmed(self):
        d = self.deal("KFC 1-for-1 Zinger till 20 Oct", when=T0 - timedelta(days=6))
        self.assertNotIn("unconfirmed", D.public(d, REF))

    def test_opening_never_unconfirmed(self):
        d = self.deal("Viral Japanese bakery I'm Donut? opens first Singapore outlet", when=T0 - timedelta(days=6))
        self.assertEqual(d["kind"], "opening")
        self.assertNotIn("unconfirmed", D.public(d, REF))

    def test_birthday_perk_never_unconfirmed(self):
        d = self.deal("KFC 1-for-1 Zinger", when=T0 - timedelta(days=6))
        d["tags"].append("birthday")   # standing offers with their own view
        self.assertNotIn("unconfirmed", D.public(d, REF))

    def test_unconfirmed_sinks_below_equal_confirmed(self):
        now = datetime(2026, 10, 8, 8, tzinfo=SGT)
        seen = iso(now - timedelta(days=5))
        dated = {"id": "a", "score": 70, "last_seen": seen}
        undated = {"id": "b", "score": 70, "last_seen": seen, "unconfirmed": True}
        fresh_weak = {"id": "c", "score": 30, "last_seen": iso(now - timedelta(hours=2))}
        self.assertLess(D.hot_rank(undated, now), D.hot_rank(dated, now))
        self.assertLess(D.hot_rank(undated, now), D.hot_rank(fresh_weak, now))

    def test_ends_today_tag_added_at_publish(self):
        d = self.deal("LiHO free topping today only")
        self.assertIn("ends-today", D.public(d, REF)["tags"])


class TotalOutage(unittest.TestCase):
    def test_all_sources_failed_writes_nothing(self):
        srcs = [{"name": "a", "type": "rss", "url": "https://x"}, {"name": "b", "type": "rss", "url": "https://y"}]
        with mock.patch.object(F, "load_sources", return_value=srcs), \
                mock.patch.object(F, "fetch", return_value={"ok": False, "items": [], "error": "HTTP 503"}), \
                mock.patch.object(F, "write_json") as wj, \
                mock.patch.object(F.os, "replace") as rep:
            rc = F.run()
        self.assertEqual(rc, 2)
        wj.assert_not_called()
        rep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
