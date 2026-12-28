"""Draw both profile themes using only Python's standard library and GitHub data."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree
import json
import os

LOGIN = 'kenzieradhika'
ROOT = Path(__file__).resolve().parents[1]
DAY = timedelta(days=1)


def github(query, **variables):
    payload = json.dumps({'query': query, 'variables': dict(login=LOGIN, **variables)})
    request = Request('https://api.github.com/graphql', data=payload.encode(), headers={
        'Authorization': 'Bearer ' + os.environ['GITHUB_TOKEN'],
        'Content-Type': 'application/json',
        'User-Agent': 'kenzieradhika-profile'
    })
    with urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get('errors'):
        raise RuntimeError([err['message'] for err in result['errors']])
    return result['data']['user']


def collect(today):
    # A single page of languages is sufficient for most projects. Fail closed if
    # GitHub returns only a partial breakdown, instead of publishing wrong ratios.
    repos = []
    after = None
    while True:
        user = github("""
          query($login: String!, $after: String) {
            user(login: $login) {
              createdAt
              repositories(first: 30, after: $after, privacy: PUBLIC,
                  ownerAffiliations: [OWNER], isFork: false) {
                pageInfo { hasNextPage endCursor }
                nodes {
                  name stargazerCount
                  languages(first: 100, orderBy: {field: SIZE, direction: DESC}) {
                    pageInfo { hasNextPage }
                    edges { size node { name } }
                  }
                }
              }
            }
          }
        """, after=after)
        page = user['repositories']
        repos.extend(page['nodes'])
        if not page['pageInfo']['hasNextPage']:
            break
        after = page['pageInfo']['endCursor']

    counts = {}
    for year in range(int(user['createdAt'][:4]), today.year + 1):
        end = min(today, date(year, 12, 31))
        data = github("""
          query($login: String!, $start: DateTime!, $end: DateTime!) {
            user(login: $login) {
              contributionsCollection(from: $start, to: $end) {
                contributionCalendar {
                  weeks { contributionDays { date contributionCount } }
                }
              }
            }
          }
        """, start=f'{year}-01-01T00:00:00Z', end=f'{end}T23:59:59Z')
        for week in data['contributionsCollection']['contributionCalendar']['weeks']:
            for item in week['contributionDays']:
                d = date.fromisoformat(item['date'])
                if d.year == year and d <= today:
                    counts[d] = item['contributionCount']
    if not counts or max(counts) < today - DAY or not repos:
        raise ValueError('Missing contribution calendar or public repositories')
    return counts, repos


def streaks(counts, today):
    """Consecutive GitHub dates. Today remains open until the day ends."""
    previous = None
    best = run = 0
    for d in sorted(counts):
        if counts[d] > 0 and d <= today:
            run = run + 1 if previous == d - DAY else 1
            best = max(best, run)
            previous = d
    current = run if previous in (today, today - DAY) else 0
    return current, best


def languages(repos):
    sizes = Counter()
    for repo in repos:
        if repo['name'].lower() == LOGIN.lower():
            continue
        if repo['languages']['pageInfo']['hasNextPage']:
            raise ValueError('Incomplete language list')
        for item in repo['languages']['edges']:
            sizes[item['node']['name']] += item['size']
    by_size = sorted(sizes.items(), key=lambda pair: (-pair[1], pair[0]))
    if len(by_size) > 6:
        by_size = by_size[:5] + [('Other', sum(n for _, n in by_size[5:]))]
    total = sum(sizes.values())
    if not total:
        raise ValueError('No language data')
    return [(name, n / total) for name, n in by_size]


def weeks(counts, today):
    """Each column is a seven-day interval. The last one includes today."""
    return [sum(counts.get(today - DAY * (7 * i + j), 0) for j in range(7))
            for i in reversed(range(12))]


def render(counts, repos, today, dark):
    bg, ink, muted, line, accent, panel = (
        ('#101012', '#f7f4ef', '#c9c4ba', '#393634', '#ffcf82', '#211e1c') if dark else
        ('#f7f1e8', '#25241f', '#544b43', '#d9cdbb', '#93511c', '#f0e4d4'))
    colors = (['#f5be75', '#9dcfba', '#ea9278', '#bcafe8', '#84b8dc', '#9b938c'] if dark else
              ['#b97825', '#437967', '#b95e43', '#8368a1', '#487ea1', '#978e84'])
    current, best = streaks(counts, today)
    shares = languages(repos)
    weekly = weeks(counts, today)
    year = sum(counts.get(today - DAY*i, 0) for i in range(365))
    stars = sum(repo['stargazerCount'] for repo in repos)
    description = (f'{year:,} contributions over 365 days, {len(repos)} public original '
                   f'repositories, {stars} stars. Streak {current} days, best {best}. '
                   + ', '.join(f'{n} {p:.1%}' for n, p in shares))
    out = [f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="838" viewBox="0 0 1080 838" role="img" aria-labelledby="info">
<title id="info">{escape(description)}</title>
<defs>
  <linearGradient id="candle" x2="0" y2="1"><stop stop-color="{accent}"/><stop offset="1" stop-color="{accent}" stop-opacity=".28"/></linearGradient>
  <clipPath id="bar"><rect x="56" y="626" width="968" height="22" rx="11"/></clipPath>
</defs>
<style>
  text {{ font-family: Arial, Helvetica, sans-serif; fill: {ink} }}
  .serif {{ font-family: Georgia, 'Times New Roman', serif }}
  .note {{ fill: {muted} }}
  .accent {{ fill: {accent} }}
  @keyframes lift {{ from {{ transform:scaleY(.08) }} to {{ transform:scaleY(1) }} }}
  @keyframes reveal {{ from {{ transform:scaleX(0) }} to {{ transform:scaleX(1) }} }}
  @keyframes flicker {{ 50% {{ transform:scale(.93,1.06) rotate(3deg) }} }}
  @keyframes light {{ 50% {{ opacity:.45 }} }}
  @media (prefers-reduced-motion:no-preference) {{
    .week {{ animation:lift .68s cubic-bezier(.22,.85,.3,1) backwards }}
    .languages {{ animation:reveal 1.1s ease-out both; transform-origin:56px 0 }}
    .flame {{ animation:flicker 2.6s ease-in-out infinite }}
    .shine {{ animation:light 3.8s ease-in-out infinite }}
  }}
</style>
<rect width="1080" height="838" rx="26" fill="{bg}"/>
<g stroke-linecap="round" stroke-linejoin="round">
<path d="M56 245H1024M56 514H1024M431 131V202M752 131V202" stroke="{line}" stroke-width="2"/>
"""]
    def text(x, y, value, size, cls='', align='start', extra=''):
        out.append(f'<text x="{x}" y="{y}" class="{cls}" font-size="{size}" '
                   f'text-anchor="{align}" {extra}>{escape(str(value))}</text>')

    text(55, 78, 'GitHub activity', 54, 'serif')
    text(1024, 74, today.strftime('%d %b %Y'), 31, 'note', 'end')
    for x, n, label in [(56, year, 'Contributions · 365d'), (485, len(repos), 'Public repos'),
                        (808, stars, 'Stars earned')]:
        text(x, 166, f'{n:,}', 75, 'serif')
        text(x, 211, label, 34, 'note')
    out.append(f'''<g transform="translate(996 139)"><path class="shine" fill="{accent}" d="M0-30L8-10 31-9 13 5 18 27 0 15-18 27-13 5-31-9-8-10Z"/></g>''')
    text(56, 309, 'Streak', 49, 'serif')
    out.append(f'''<g transform="translate(225 308)"><g class="flame">
      <path fill="{accent}" d="M0 0C-29-1-19-29-12-34Q-12-22-6-22Q4-35-4-52C22-36 26-2 0 0"/>
      <path fill="{bg}" d="M0-3Q-11-5-5-16Q1-14 2-25Q14-7 0-3"/></g></g>''')
    for x, n, label in [(56, current, 'Current'), (303, best, 'Longest')]:
        text(x, 405, n, 79, 'serif')
        text(x, 462, label + ' · days', 30, 'note')
    out.append(f'<rect x="548" y="277" width="476" height="204" rx="20" fill="{panel}"/>')
    text(581, 326, 'Last 12 weeks', 32, 'note')
    for i, value in enumerate(weekly):
        h = max(5, round(value * 102 / max(1, max(weekly))))
        out.append(f'<g transform="translate({583+i*35} 452)"><rect class="week" '
                   f'style="animation-delay:{i*45}ms" y="{-h}" width="24" height="{h}" '
                   f'rx="4" fill="url(#candle)" opacity="{1 if value else .25}"/></g>')
    text(56, 588, 'Top languages', 51, 'serif')
    text(1024, 584, 'By code size', 31, 'note', 'end')
    out.append('<g clip-path="url(#bar)"><g class="languages">')
    x = 56
    for i, (_, share) in enumerate(shares):
        out.append(f'<rect x="{x:.2f}" y="626" width="{968*share+.1:.2f}" height="22" fill="{colors[i]}"/>')
        x += 968*share
    out.append('</g></g>')
    for i, (name, share) in enumerate(shares):
        x, y = 57 + (i%3)*330, 719 + (i//3)*66
        pct = f'{share:.1%}' if share >= .0005 else '<0.1%'
        out.append(f'<circle cx="{x+10}" cy="{y-11}" r="10" fill="{colors[i]}"/>')
        text(x+34, y, name, 31, extra='textLength="167" lengthAdjust="spacingAndGlyphs"' if len(name)>10 else '')
        text(x+299, y, pct, 30, 'note', 'end')
    out.append('</g></svg>')
    return '\n'.join(out) + '\n'


if __name__ == '__main__':
    today = datetime.now(timezone.utc).date()
    data = collect(today)
    for mode in ['day', 'night']:
        content = render(*data, today, mode == 'night')
        ElementTree.fromstring(content)
        dest = ROOT / 'assets' / mode / 'stats.svg'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding='utf-8')
