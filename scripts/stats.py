"""Genera dist/stats.svg con datos reales de la API GraphQL de GitHub."""
import json, os, urllib.request
from html import escape

def gql(query, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {os.environ['GH_TOKEN']}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        raise SystemExit(body["errors"])
    return body["data"]["user"]

USER_QUERY = """query($login:String!){user(login:$login){contributionsCollection{
 totalCommitContributions totalPullRequestContributions
 contributionCalendar{totalContributions weeks{contributionDays{contributionCount}}}}}}"""

REPOS_QUERY = """query($login:String!,$cursor:String){user(login:$login){
 repositories(first:100,after:$cursor,ownerAffiliations:OWNER,isFork:false){
  pageInfo{hasNextPage endCursor}
  nodes{languages(first:20){edges{size node{name}}}}}}}"""

def streaks(days):
    best = run = 0
    for n in days:
        run = run + 1 if n else 0
        best = max(best, run)
    # el día de hoy sin commits todavía no corta la racha
    tail = days if days and days[-1] else days[:-1]
    current = 0
    for n in reversed(tail):
        if not n:
            break
        current += 1
    return current, best

def render(c, langs):
    cal = c["contributionCalendar"]
    days = [d["contributionCount"] for w in cal["weeks"] for d in w["contributionDays"]]
    current, best = streaks(days)
    metrics = [("CONTRIBUCIONES", cal["totalContributions"]),
               ("COMMITS PÚBLICOS", c["totalCommitContributions"]),
               ("PULL REQUESTS", c["totalPullRequestContributions"]),
               ("RACHA ACTUAL", current), ("MEJOR RACHA", best)]
    o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 850 330" font-family="Consolas,Menlo,monospace">',
         '<rect x="1" y="1" width="848" height="328" rx="10" fill="#0A0A0A" stroke="#8B0F1A" stroke-width="2"/>',
         '<text x="30" y="38" font-size="15" fill="#FF2A3C">&gt; ESTADÍSTICAS · último año</text>']
    for i, (label, value) in enumerate(metrics):
        x = 93 + i * 166
        o.append(f'<text x="{x}" y="95" text-anchor="middle" font-size="34" font-weight="bold" fill="#FFFFFF">{value}</text>')
        o.append(f'<text x="{x}" y="118" text-anchor="middle" font-size="11" fill="#FF2A3C">{label}</text>')
    o.append('<text x="30" y="165" font-size="15" fill="#FF2A3C">&gt; LENGUAJES · repos propios</text>')
    total = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:6]
    for i, (name, size) in enumerate(top):
        y, pct = 192 + i * 23, size * 100 / total
        o.append(f'<text x="30" y="{y}" font-size="13" fill="#DDDDDD">{escape(name)}</text>')
        o.append(f'<rect x="200" y="{y-10}" width="540" height="10" rx="5" fill="#1C1C1C"/>')
        o.append(f'<rect x="200" y="{y-10}" width="{max(pct*5.4, 3):.1f}" height="10" rx="5" fill="#E11D2E"/>')
        o.append(f'<text x="820" y="{y}" text-anchor="end" font-size="12" fill="#AAAAAA">{pct:.1f}%</text>')
    return "".join(o) + "</svg>"

def main():
    login = os.environ["GH_USER"]
    contrib = gql(USER_QUERY, login=login)["contributionsCollection"]
    langs, cursor = {}, None
    while True:
        page = gql(REPOS_QUERY, login=login, cursor=cursor)["repositories"]
        for repo in page["nodes"]:
            for e in repo["languages"]["edges"]:
                langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    os.makedirs("dist", exist_ok=True)
    with open("dist/stats.svg", "w", encoding="utf-8") as f:
        f.write(render(contrib, langs))

if __name__ == "__main__":
    main()
