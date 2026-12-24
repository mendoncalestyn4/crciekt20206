"""What the stats server remembers: the careers saved on this PC (each kept ready in memory until its file changes),
the one on screen, the teams you play as, the logos, and the watched Scorecards folders.

The same files and the same engine code as the old site (ccstats/local.py: CareerStore, CareerSettings,
Watcher), so the two sites can run side by side on the same careers."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from ccstats import fixtures as FX
from ccstats import hosts as HO
from ccstats import local as L
from ccstats import logos as LG
from ccstats.loader import Career
from ccstats.local import CareerSettings, CareerStore, Watcher

from . import theme


class Site:
    def __init__(self, store: CareerStore | None = None):
        self.store = store or CareerStore()
        self.watcher = Watcher(self.store)
        self.lock = threading.RLock()
        self._careers: dict[str, tuple[tuple, Career]] = {}   # name -> (file signature, career)
        self._venues: dict[str, tuple[tuple, Career]] = {}    # name -> (schedule, career with its home / away)
        self._logos: tuple[tuple, LG.LogoBook] | None = None
        self._logos_looked: tuple[float, tuple] = (0.0, ())   # when the logo folders were last looked in, and which
        self.current_name: str | None = self.store.last_used()
        self.checked_at: float = 0.0

    # ------------------------------------------------------------------ careers
    def names(self) -> list[str]:
        return self.store.names()

    def _sig(self, name: str) -> tuple:
        f = self.store._dir(name) / "career.stats-pack.zip"
        st = f.stat()
        return st.st_mtime_ns, st.st_size

    def career(self, name: str | None = None) -> Career | None:
        """A saved career (the one on screen when no name is given), read again only when its file changes, with
        home and away taken from your schedule as the old site does. None when there is no such career."""
        name = self.current() if name is None else name
        if not name or name not in self.names():
            return None
        with self.lock:
            try:
                sig = self._sig(name)
            except OSError:
                return None
            hit = self._careers.get(name)
            if hit is None or hit[0] != sig:
                c, _ = self.store.load(name)
                c.count_fielding = False   # no fielding anywhere on the new site (14 November; ccstats.stats)
                self._over(name, c)
                self._careers[name] = (sig, c)
                self._venues.pop(name, None)
            c = self._careers[name][1]
            s = self.settings(name)
            fx = s.fixtures if s is not None else []
            hosts = dict(s.hosts or {}) if s is not None else {}
            if not fx and not hosts:
                return c
            key = (json.dumps(fx, sort_keys=True, default=str), json.dumps(hosts, sort_keys=True))
            v = self._venues.get(name)
            if v is None or v[0] != key or v[2] is not c:          # (the career itself, held here: its place in memory could be another's once it's gone)
                adj = c
                try:     # the tournaments' hosts (ccstats/hosts.py), then the schedule's neutral series
                    adj = HO.with_hosts(adj, hosts)
                except Exception:  # noqa: BLE001 - hosts that can't be applied must never stop the site
                    adj = c
                if fx:
                    try:
                        adj = FX.with_venues(adj, FX.track(adj, fx))
                    except Exception:  # noqa: BLE001 - a schedule that can't be read must never stop the site
                        pass
                adj.count_fielding = False
                if v is not None and v[1] is not c and v[1] is not adj:      # (with your schedule as it was)
                    self._let_go(v[1])
                self._venues[name] = (key, adj, c)
            return self._venues[name][1]

    def _over(self, name: str, new: Career | None = None) -> None:
        """The career as it was isn't the one shown any more (called with the lock held; `new`: the one that is): what's still being worked out for it, and nobody is
        waiting for, stops (progress.py), and nothing is carried over from its last work (cache.py). Its sums go with it, at once: they point back at it, and Python's own
        tidying up came round for them after minutes (24 December: seven gigabytes while one batch of matches came in)."""
        for held in (self._careers.get(name), self._venues.get(name)):
            if held is not None and held[1] is not new:
                self._let_go(held[1])

    @staticmethod
    def _let_go(career: Career) -> None:
        career._gone = True
        for k in ("_on_career", "_venue_base"):
            career.__dict__.pop(k, None)

    def current(self) -> str | None:
        """The career on screen: the one chosen here, or (none yet, or it was deleted) the one opened last on this PC."""
        if not self.current_name or self.current_name not in self.names():
            self.current_name = self.store.last_used()
        return self.current_name

    def settings(self, name: str | None = None) -> CareerSettings | None:
        name = name or self.current()
        if not name:
            return None
        try:
            return self.store.load_settings(name)[1]
        except (OSError, ValueError, TypeError):
            return None

    def select(self, name: str) -> None:
        """Put a career on screen, and remember it for next time (the old site opens on it too)."""
        if name not in self.names():
            raise KeyError(name)
        self.current_name = name
        L.write_atomic(self.store.root / "last.json", json.dumps({"career": name}))

    def raw(self, name: str) -> Career | None:
        """The career as read (before your schedule's home and away), from memory when it's open: a Data check
        change starts from it instead of reading it from disk again."""
        self.career(name)
        with self.lock:
            hit = self._careers.get(name)
            return hit[1] if hit is not None else None

    def keep(self, name: str, career: Career) -> None:
        """A career just saved (a Data check change): kept in memory as it is, never read back from disk again."""
        career.count_fielding = False
        career.name = name
        with self.lock:
            self._over(name, career)
            self._careers[name] = (self._sig(name), career)
            self._venues.pop(name, None)

    def forget(self, name: str) -> None:
        """Drop a career from memory (its file changed under us, e.g. after a sync)."""
        with self.lock:
            self._over(name)
            self._careers.pop(name, None)
            self._venues.pop(name, None)

    # ------------------------------------------------------------------ your teams
    def my_teams(self, career: Career | None = None, unplayed: bool = False) -> list[str]:
        """The teams you play as in this career: those with a match in it, or with `unplayed`, also the ones picked
        before their first match (exactly as the old site, ui/state.my_teams)."""
        career = career if career is not None else self.career()
        if career is None:
            return []
        s = self.settings(career.name)
        picked = s.my_teams if s is not None else []
        teams = set(career.matches.home) | set(career.matches.away)
        return [t for t in picked if unplayed or t in teams]

    def schedule(self, career: Career | None = None) -> list[dict]:
        """Your schedule (Fixtures): every match and tournament you've added for this career."""
        career = career if career is not None else self.career()
        s = self.settings(career.name) if career is not None else None
        return list(s.fixtures) if s is not None else []

    def notes(self, career: Career | None = None) -> dict:
        """Your notes on matches, by scorecard file name (saved with the career on this PC)."""
        career = career if career is not None else self.career()
        s = self.settings(career.name) if career is not None else None
        return dict(s.notes) if s is not None else {}

    def set_note(self, source: str, text: str) -> str:
        """Save (or, empty, remove) your note on a match; the old site reads the same file."""
        name = self.current()
        if not name:
            raise KeyError("no career")
        with self.lock:
            _, s = self.store.load_settings(name, fresh=True)
            text = text.strip()
            if text:
                s.notes[source] = text
            else:
                s.notes.pop(source, None)
            self.store.save_settings(s)
        return text

    # ------------------------------------------------------------------ remembered picks
    REMEMBERED = ("section", "season", "team", "event")

    def remembered(self, career: Career | None = None) -> dict:
        """The section, season, team and competition you last picked on any page (the old site's "remembered",
        ui/state.py): every page opens on them when they're among its choices."""
        career = career if career is not None else self.career()
        s = self.settings(career.name) if career is not None else None
        r = dict(s.remembered) if s is not None else {}
        if r.get("section") == "Overall" and career is not None:      # every competition there is by now, new ones too
            from ccstats.competitions import ordered
            r["section"] = "|".join(ordered(career.matches, career.matches.section.unique()))
        return {k: str(v) for k, v in r.items() if k in self.REMEMBERED and v is not None}

    def remember(self, kind: str, value: str) -> dict:
        """Keep a pick for every page, saved with the career on this PC (the old site reads the same file)."""
        if kind not in self.REMEMBERED:
            raise ValueError(kind)
        name = self.current()
        if not name:
            raise KeyError("no career")
        with self.lock:
            _, s = self.store.load_settings(name, fresh=True)
            r = dict(s.remembered or {})
            r[kind] = value
            s.remembered = r
            self.store.save_settings(s)
        return r

    def update_named(self, name: str, change):
        """`update_settings` for a career by name (the folder watcher's career may not be the one on screen)."""
        with self.lock:
            _, s = self.store.load_settings(name, fresh=True)
            out = change(s)
            self.store.save_settings(s)
        return out

    def alerts(self, career: Career, added: list[str]) -> list[dict]:
        """The new alerts for these new matches (ccstats/alerts.py), each said once, and kept in the log the daily
        summary reads."""
        from ccstats import alerts as AL
        s = self.settings(career.name)
        if s is None:
            return []
        teams = [t for t in s.my_teams]
        found, seen = AL.check(career, added, teams, list(s.goals), dict(s.alerts_seen))
        now = time.time()
        log = [dict(at=now, kind="matches", title="New matches", text=f"{len(added)} new match{'es' if len(added) != 1 else ''}")] \
            if added else []
        log += [dict(at=now, **a) for a in found]

        def put(x):
            x.alerts_seen = seen
            x.alert_log = (list(x.alert_log) + log)[-400:]
        self.update_named(career.name, put)
        return found

    def update_settings(self, change):
        """Change the career's saved settings in one step (read fresh, `change(settings)`, saved), so two changes at
        once never lose one another. Returns what `change` returns. The old site reads the same file."""
        name = self.current()
        if not name:
            raise KeyError("no career")
        with self.lock:
            _, s = self.store.load_settings(name, fresh=True)
            out = change(s)
            self.store.save_settings(s)
        return out

    def inbox_state(self, career: Career | None = None) -> dict:
        """Which inbox messages you have read and removed: {"read": set, "removed": set}."""
        career = career if career is not None else self.career()
        s = self.settings(career.name) if career is not None else None
        box = dict(s.inbox) if s is not None else {}
        return {"read": set(box.get("read", [])), "removed": set(box.get("removed", []))}

    def set_inbox(self, read: list[str], removed: list[str]) -> dict:
        """Mark messages read and remove messages (added to what's there); saved with the career on this PC."""
        name = self.current()
        if not name:
            raise KeyError("no career")
        with self.lock:
            _, s = self.store.load_settings(name, fresh=True)
            box = dict(s.inbox or {})
            for key, ids in (("read", read), ("removed", removed)):
                box[key] = sorted(set(box.get(key, [])) | {str(i) for i in ids})[-5000:]
            s.inbox = box
            self.store.save_settings(s)
        return {"read": set(box["read"]), "removed": set(box["removed"])}

    def theme(self, nation: str | None = "") -> dict:
        """The colours: a nation's when one is asked for (a preview), else your first national side's."""
        if nation:
            return theme.tokens(nation)
        return theme.for_teams(self.my_teams(unplayed=True))

    # ------------------------------------------------------------------ logos
    def logo_places(self) -> list[Path]:
        chosen = str(self.store.preferences().get("logos_folder") or "")
        folders = [s.folder for n in self.names() if (s := self.settings(n)) and s.folder]
        return LG.places(chosen, folders, self.store.root)

    LOGOS_EVERY = 5.0   # seconds: the logo folders are looked in again at most this often

    def logos(self) -> LG.LogoBook:
        """Which picture goes with which name, matched again when a file or folder changes (looked for at most every
        LOGOS_EVERY seconds: every logo on a page looked through the game's Scorecards folder, thousands of files, so
        a page asking for dozens of logos at once showed some of them late, found 16 December)."""
        places = tuple(str(p) for p in self.logo_places())
        with self.lock:
            at, where = self._logos_looked
            if self._logos is not None and where == places and time.time() - at < self.LOGOS_EVERY:
                return self._logos[1]
        found = LG.find([Path(p) for p in places])
        stamp = LG.stamp(found)
        with self.lock:
            self._logos_looked = (time.time(), places)
            if self._logos is None or self._logos[0] != stamp:
                self._logos = (stamp, LG.LogoBook(found))
            return self._logos[1]

    # ------------------------------------------------------------------ watching
    def sync(self, arrived=None, begun=None, every: float = 0) -> list[dict]:
        """Check every watched Scorecards folder once (and make the weekly backups), as the old site does every
        20 seconds. Returns what happened, for the browser: new matches (with any records they broke), files that
        couldn't be read. `arrived(name)` is called as soon as a career has its new matches, before the records and the
        alerts are looked for (24 December: the pages begin to be got ready then, not seconds later). `begun()`, `every`: ccstats/local.py's Watcher."""
        from ccstats.records import new_records
        self.checked_at = time.time()
        events: list[dict] = []
        try:   # every career's weekly backup, each one checked by reading it back (your picks, 26 November)
            _, problems = self.store.checked_backup_all_due()
            events += [dict(type="problem", where="backups", what=w) for w in problems]
        except OSError:
            pass  # a full or read-only disk must never stop the site; the next check tries again
        folders = sorted({s.folder for n in self.names() if (s := self.settings(n)) and s.folder})
        for folder in folders:
            try:
                # (the career with the new matches takes its place the moment it's saved: 24 December, it was read back from its file, every card's
                # rows worked out a second time)
                res = self.watcher.sync(folder, together=self.lock, then=self.keep, begun=begun, held=self.raw, every=every)
            except Exception:  # noqa: BLE001 - a half-written file or a busy disk: the next check tries again
                continue
            if res is None:
                continue
            res.career.report = res.career.report_as_read()      # (what became of the new files is in `res`; the career says what it does when it's opened)
            if res.added:
                if arrived is not None:
                    arrived(res.career.name)
                # (the career as the pages show it, with your schedule's home and away sides: an alert says what the page says, and the pages
                # find what it needed ready)
                seen = self.career(res.career.name) or res.career
                try:
                    records = new_records(seen, res.added)[:5]
                except Exception:  # noqa: BLE001 - the records must never stop the news of new matches
                    records = []
                try:   # goals reached, series won, milestones, career bests, streaks, ranking moves (stage 4)
                    alerts = self.alerts(seen, res.added)[:8]
                except Exception:  # noqa: BLE001 - an alert must never stop the news of new matches
                    alerts = []
                if records:
                    try:
                        self.update_named(res.career.name, lambda x: setattr(x, "alert_log", (list(x.alert_log) + [
                            dict(at=time.time(), kind="record", title="New record!", text=r) for r in records])[-400:]))
                    except Exception:  # noqa: BLE001
                        pass
                events.append(dict(type="matches", career=res.career.name, added=len(res.added), records=records,
                                   alerts=alerts))
            if res.failed:
                events.append(dict(type="failed", career=res.career.name,
                                   files=[dict(file=f, reason=why) for f, why in res.failed]))
        return events

    def folders(self) -> list[str]:
        return sorted({s.folder for n in self.names() if (s := self.settings(n)) and s.folder})
