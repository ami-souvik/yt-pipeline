"""Stage 1: Research Indian persona via Tavily Search API with free open-source fallbacks."""

from __future__ import annotations

import html
import logging
import re
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import httpx

from pipeline.config import Settings
from pipeline.models import ResearchPacket, SourceCitation

logger = logging.getLogger(__name__)

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
WIKIPEDIA_API_URL = "https://en.wikipedia.org/w/api.php"
WIKIPEDIA_REST_SUMMARY_URL = "https://en.wikipedia.org/api/rest_v1/page/summary"
DDG_LITE_URL = "https://lite.duckduckgo.com/lite/"
DEFAULT_USER_AGENT = "yt-pipeline/0.1 (educational documentary research script)"


def _build_mock_research(slug: str, persona_name: str, angle_hint: str) -> ResearchPacket:
    """Return deterministic, historically accurate research packet for --mock mode."""
    return ResearchPacket(
        slug=slug,
        persona_name=persona_name,
        summary=(
            "Verghese Kurien (1921-2012), known as the Father of the White Revolution in India, "
            "transformed India from a milk-deficient nation into the world's largest milk producer "
            "through the cooperative Amul model and Operation Flood."
        ),
        biography_points=[
            "Born on 26 November 1921 in Kozhikode, Kerala; trained as a mechanical engineer.",
            "Sent on a government scholarship to Michigan State University, then assigned reluctantly to Anand, Gujarat in 1949.",
            "Partnered with Tribhuvandas Patel and farmer cooperatives to break the monopoly of middlemen in Kaira district.",
        ],
        turning_points=[
            "Fixed buffalo milk powder production in Anand, proving cooperatives could outperform multinational dairy firms.",
            "Co-founded and scaled the Amul brand around farmer-owned village dairy societies.",
            "Launched Operation Flood in 1970 as chairman of the National Dairy Development Board (NDDB).",
        ],
        verified_facts=[
            "Operation Flood launched in 1970 and ran across three phases through 1996.",
            "India overtook the United States as the world's largest milk producer in 1998.",
            "By 2012, India produced over 127 million metric tons of milk annually (nearly 5x 1950s levels).",
            "Kurien received the Padma Vibhushan, Ramon Magsaysay Award, and World Food Prize (1989).",
        ],
        controversies=[
            "Faced pushback from private traders and bureaucracy while keeping cooperatives independent of political interference.",
            "Late-career boardroom governance disputes at the Institute of Rural Management Anand (IRMA) in the mid-2000s.",
        ],
        sources=[
            SourceCitation(
                title="Amul — Dr. Verghese Kurien Biography (Mock Source)",
                url="https://amul.com/m/dr-v-kurien",
                snippet="Official overview of Dr. Verghese Kurien's work building the Anand cooperative pattern.",
                score=0.99,
            ),
            SourceCitation(
                title="World Food Prize — 1989 Laureate: Verghese Kurien (Mock Source)",
                url="https://www.worldfoodprize.org/en/laureates/19871999_laureates/1989_kurien/",
                snippet="Recognized for conceiving and implementing Operation Flood, the largest agricultural development program.",
                score=0.98,
            ),
            SourceCitation(
                title="Britannica — Verghese Kurien (Mock Source)",
                url="https://www.britannica.com/biography/Verghese-Kurien",
                snippet=f"Biographical record covering {angle_hint or 'the White Revolution in India'}.",
                score=0.95,
            ),
        ],
    )


async def _query_tavily(api_key: str, query: str, max_results: int = 5) -> dict:
    payload = {
        "api_key": api_key,
        "query": query,
        "search_depth": "advanced",
        "include_answer": True,
        "max_results": max_results,
    }
    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(TAVILY_SEARCH_URL, json=payload)
        resp.raise_for_status()
        return resp.json()


async def _run_tavily_research(
    *,
    slug: str,
    persona_name: str,
    angle_hint: str,
    api_key: str,
) -> ResearchPacket:
    queries = [
        f"{persona_name} biography early life education India",
        f"{persona_name} turning point major achievement numbers dates",
        f"{persona_name} controversies criticism challenges legacy",
    ]
    if angle_hint:
        queries.append(f"{persona_name} {angle_hint}")

    sources: list[SourceCitation] = []
    seen_urls: set[str] = set()
    summary_parts: list[str] = []
    bio_points: list[str] = []
    turning_points: list[str] = []
    facts: list[str] = []
    controversies: list[str] = []

    for idx, q in enumerate(queries):
        logger.info("[research] Tavily query %d/%d: %s", idx + 1, len(queries), q)
        data = await _query_tavily(api_key, q)
        answer = (data.get("answer") or "").strip()
        if answer:
            summary_parts.append(answer)
            if idx == 0:
                bio_points.append(answer)
            elif idx == 1:
                turning_points.append(answer)
            elif idx == 2:
                controversies.append(answer)
            else:
                facts.append(answer)

        for item in data.get("results") or []:
            url = str(item.get("url") or "").strip()
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            snippet = str(item.get("content") or "").strip()
            sources.append(
                SourceCitation(
                    title=str(item.get("title") or url),
                    url=url,
                    snippet=snippet[:600],
                    score=float(item["score"]) if item.get("score") is not None else None,
                )
            )
            if snippet and idx == 1:
                facts.append(snippet[:320])

    return ResearchPacket(
        slug=slug,
        persona_name=persona_name,
        summary=" ".join(summary_parts)[:1500] or f"Research compiled for {persona_name}.",
        biography_points=bio_points,
        turning_points=turning_points,
        verified_facts=facts[:10],
        controversies=controversies,
        sources=sources,
    )


def _split_wiki_sections(extract: str) -> dict[str, str]:
    """Split a plain-text Wikipedia extract into {section_title_lower: text}."""
    sections: dict[str, str] = {"lead": ""}
    current = "lead"
    buf: list[str] = []
    for line in extract.splitlines():
        m = re.match(r"^==+\s*(.+?)\s*==+$", line.strip())
        if m:
            sections[current] = " ".join(buf).strip()
            current = m.group(1).strip().lower()
            buf = []
        elif line.strip():
            buf.append(line.strip())
    sections[current] = " ".join(buf).strip()
    return sections


def _clean_html(raw: str) -> str:
    no_tags = re.sub(r"<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(no_tags)).strip()


def _unwrap_ddg_url(href: str) -> str:
    href = html.unescape(href).strip()
    if href.startswith("//"):
        href = "https:" + href
    parsed = urlparse(href)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        qs = parse_qs(parsed.query)
        uddg = qs.get("uddg")
        if uddg:
            return unquote(uddg[0])
    return href


async def _fetch_wikipedia_data(
    persona_name: str,
    client: httpx.AsyncClient,
) -> tuple[str, dict[str, str], list[SourceCitation]]:
    """Query free MediaWiki + REST APIs for structured biography and citations."""
    sources: list[SourceCitation] = []

    # 1. Resolve canonical Wikipedia page title via search API
    search_resp = await client.get(
        WIKIPEDIA_API_URL,
        params={
            "action": "query",
            "list": "search",
            "srsearch": persona_name,
            "srlimit": 3,
            "format": "json",
        },
    )
    search_resp.raise_for_status()
    hits = (search_resp.json().get("query") or {}).get("search") or []
    if not hits:
        return "", {}, sources

    page_title = str(hits[0]["title"])
    page_slug = page_title.replace(" ", "_")

    # 2. Fetch summary via REST API
    summary = ""
    try:
        sum_resp = await client.get(f"{WIKIPEDIA_REST_SUMMARY_URL}/{page_slug}")
        if sum_resp.status_code == 200:
            sum_json = sum_resp.json()
            summary = str(sum_json.get("extract") or "").strip()
            canonical = (
                ((sum_json.get("content_urls") or {}).get("desktop") or {}).get("page")
                or f"https://en.wikipedia.org/wiki/{page_slug}"
            )
            sources.append(
                SourceCitation(
                    title=f"{page_title} — Wikipedia",
                    url=str(canonical),
                    snippet=summary[:600],
                    score=1.0,
                )
            )
    except httpx.HTTPError as exc:
        logger.debug("[research] Wikipedia summary fetch failed: %s", exc)

    # 3. Fetch full plain-text extract + section breakdown
    extract_resp = await client.get(
        WIKIPEDIA_API_URL,
        params={
            "action": "query",
            "prop": "extracts",
            "explaintext": "1",
            "titles": page_title,
            "format": "json",
            "redirects": "1",
        },
    )
    extract_resp.raise_for_status()
    pages = (extract_resp.json().get("query") or {}).get("pages") or {}
    extract_text = ""
    for page_obj in pages.values():
        extract_text = str(page_obj.get("extract") or "")
        break

    sections = _split_wiki_sections(extract_text) if extract_text else {}
    if not summary and sections.get("lead"):
        summary = sections["lead"][:1200]

    # Add secondary Wikipedia search hits as bonus citations
    for hit in hits[1:]:
        title = str(hit.get("title") or "").strip()
        if not title:
            continue
        url = f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"
        sources.append(
            SourceCitation(
                title=f"{title} — Wikipedia",
                url=url,
                snippet=_clean_html(str(hit.get("snippet") or ""))[:400],
                score=0.75,
            )
        )

    return summary, sections, sources


async def _fetch_ddg_lite_results(
    query: str,
    client: httpx.AsyncClient,
    max_results: int = 5,
) -> list[SourceCitation]:
    """Query free DuckDuckGo Lite HTML endpoint (no API key required)."""
    resp = await client.post(DDG_LITE_URL, data={"q": query})
    resp.raise_for_status()
    body = resp.text

    link_matches = re.findall(
        r'<a[^>]+class=["\']result-link["\'][^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
        body,
        flags=re.IGNORECASE | re.DOTALL,
    )
    snippet_matches = re.findall(
        r'<td[^>]+class=["\']result-snippet["\'][^>]*>(.*?)</td>',
        body,
        flags=re.IGNORECASE | re.DOTALL,
    )

    citations: list[SourceCitation] = []
    for idx, (href, raw_title) in enumerate(link_matches[:max_results]):
        url = _unwrap_ddg_url(href)
        if not url.startswith("http"):
            continue
        title = _clean_html(raw_title) or url
        snippet = _clean_html(snippet_matches[idx]) if idx < len(snippet_matches) else ""
        citations.append(
            SourceCitation(
                title=title,
                url=url,
                snippet=snippet[:500],
                score=round(0.9 - idx * 0.05, 2),
            )
        )
    return citations


def _extract_section_matches(sections: dict[str, str], keywords: tuple[str, ...]) -> list[str]:
    out: list[str] = []
    for sec_name, text in sections.items():
        if not text:
            continue
        if any(kw in sec_name for kw in keywords):
            out.append(text[:900])
    return out


async def _run_opensource_research(
    *,
    slug: str,
    persona_name: str,
    angle_hint: str,
    include_ddg: bool = True,
) -> ResearchPacket:
    """Zero-key open-source research combining Wikipedia APIs and DuckDuckGo Lite."""
    headers = {"User-Agent": DEFAULT_USER_AGENT}
    sources: list[SourceCitation] = []
    seen_urls: set[str] = set()
    summary = ""
    sections: dict[str, str] = {}

    async with httpx.AsyncClient(timeout=30.0, headers=headers, follow_redirects=True) as client:
        logger.info("[research] Open-source fallback: querying Wikipedia for %s", persona_name)
        try:
            summary, sections, wiki_sources = await _fetch_wikipedia_data(persona_name, client)
            for s in wiki_sources:
                if s.url not in seen_urls:
                    seen_urls.add(s.url)
                    sources.append(s)
        except Exception as exc:
            logger.warning("[research] Wikipedia lookup failed: %s", exc)

        ddg_snippets: list[str] = []
        if include_ddg:
            ddg_queries = [
                f"{persona_name} biography key achievements dates",
                f"{persona_name} controversy challenges legacy {angle_hint}".strip(),
            ]
            for q in ddg_queries:
                logger.info("[research] Open-source fallback: querying DuckDuckGo Lite: %s", q)
                try:
                    hits = await _fetch_ddg_lite_results(q, client, max_results=5)
                    for h in hits:
                        if h.url not in seen_urls:
                            seen_urls.add(h.url)
                            sources.append(h)
                            if h.snippet:
                                ddg_snippets.append(h.snippet)
                except Exception as exc:
                    logger.warning("[research] DuckDuckGo Lite query failed (%s); continuing.", exc)

    if not summary and not sources:
        raise RuntimeError(
            f"Open-source research returned no results for '{persona_name}'. "
            "Check network access or set TAVILY_API_KEY."
        )

    bio_points = _extract_section_matches(
        sections, ("early life", "education", "background", "biography", "personal")
    )
    if not bio_points and sections.get("lead"):
        bio_points = [sections["lead"][:900]]

    turning_points = _extract_section_matches(
        sections, ("career", "work", "achievement", "contribution", "amul", "flood", "legacy", "award")
    )
    controversies = _extract_section_matches(
        sections, ("controvers", "criticism", "dispute", "conflict", "opposition", "resign")
    )

    # Pull sentence-level numeric/dated facts for grounding the fact-check pass.
    combined_text = " ".join([sections.get("lead", ""), *turning_points])
    fact_sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+", combined_text)
        if re.search(r"\b(1[89]\d{2}|20\d{2}|million|billion|crore|percent|%)\b", s)
        and len(s.strip()) > 25
    ]
    verified_facts = (fact_sentences[:8] + ddg_snippets[:4])[:10]

    return ResearchPacket(
        slug=slug,
        persona_name=persona_name,
        summary=(summary or (ddg_snippets[0] if ddg_snippets else f"Research for {persona_name}."))[:1500],
        biography_points=bio_points[:5],
        turning_points=turning_points[:5],
        verified_facts=verified_facts,
        controversies=controversies[:4] or [s for s in ddg_snippets if re.search(r"controvers|critic|disput|oppos", s, re.I)][:3],
        sources=sources,
    )


async def run_research(
    *,
    slug: str,
    persona_name: str,
    angle_hint: str,
    episode_dir: Path,
    settings: Settings,
    mock: bool = False,
) -> ResearchPacket:
    """Research persona via Tavily (if configured) with free open-source fallbacks."""
    out_path = episode_dir / "research.json"
    episode_dir.mkdir(parents=True, exist_ok=True)

    provider = "mock" if mock else settings.research_provider

    if provider == "mock":
        logger.info("[research] MOCK mode: writing deterministic research for %s", persona_name)
        packet = _build_mock_research(slug, persona_name, angle_hint)
    elif provider == "tavily":
        if not settings.tavily_api_key:
            raise ValueError(
                "TAVILY_API_KEY is required when RESEARCH_PROVIDER=tavily "
                "(set RESEARCH_PROVIDER=auto or opensource to use the free fallback)."
            )
        packet = await _run_tavily_research(
            slug=slug,
            persona_name=persona_name,
            angle_hint=angle_hint,
            api_key=settings.tavily_api_key,
        )
    elif provider == "wikipedia":
        packet = await _run_opensource_research(
            slug=slug,
            persona_name=persona_name,
            angle_hint=angle_hint,
            include_ddg=False,
        )
    elif provider == "opensource":
        packet = await _run_opensource_research(
            slug=slug,
            persona_name=persona_name,
            angle_hint=angle_hint,
            include_ddg=True,
        )
    else:  # auto
        if settings.tavily_api_key:
            try:
                packet = await _run_tavily_research(
                    slug=slug,
                    persona_name=persona_name,
                    angle_hint=angle_hint,
                    api_key=settings.tavily_api_key,
                )
            except Exception as exc:
                logger.warning(
                    "[research] Tavily failed (%s); falling back to open-source Wikipedia + DuckDuckGo.",
                    exc,
                )
                packet = await _run_opensource_research(
                    slug=slug,
                    persona_name=persona_name,
                    angle_hint=angle_hint,
                    include_ddg=True,
                )
        else:
            logger.info(
                "[research] TAVILY_API_KEY not set — using free open-source Wikipedia + DuckDuckGo fallback."
            )
            packet = await _run_opensource_research(
                slug=slug,
                persona_name=persona_name,
                angle_hint=angle_hint,
                include_ddg=True,
            )

    out_path.write_text(packet.model_dump_json(indent=2), encoding="utf-8")
    logger.info("[research] Saved %d citations to %s", len(packet.sources), out_path)
    return packet
