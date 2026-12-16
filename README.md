# 호기심 공구함 (bibi0108.github.io)

김은모의 호기심꽂이 아카이브. 네이버 블로그(blog.naver.com/bibi0108)에 연재한 글을 정적 HTML로 옮겨 둔 사이트입니다.

글은 데이터(`content/`, `data/`)로, 페이지 껍데기와 레이아웃은 템플릿(`templates/`)으로 분리되어 있고, `scripts/build.py`가 이 둘을 합쳐 배포용 HTML을 만듭니다. 저장소 루트의 `index.html`, `poems.html`, `blocks.html`, `posts/*.html`은 모두 빌드 산출물입니다. 직접 고치지 말고 원본을 고친 뒤 다시 빌드하세요.

## 구조

```
content/
  posts/01-devices.json … 11-brain-rest.json   글 한 편 = 파일 하나
  index.json                                   홈(서랍) 문구
  poems.json                                   시 서랍 문구와 시
  blocks.json                                  질문 블록 페이지 문구와 카드 45개
data/
  references.json                              통합 참고문헌 DB (ID → 문헌)
templates/
  post.html  index.html  poems.html  blocks.html   페이지 껍데기
  partials/                                    head·header·footer·카드·참고문헌 목록 조각
scripts/
  build.py                                     content + data + templates → HTML
  check.py                                     빌드 결과 검증 (커밋본 / 리팩토링 전 사본과 비교)
index.html  poems.html  blocks.html  posts/*.html   빌드 산출물 (커밋 대상)
style.css  assets/img/  sitemap.xml  robots.txt .nojekyll    그대로 서빙되는 정적 파일
```

## 빌드

Python 3.9 이상, 외부 패키지 없음. 저장소 루트에서:

```bash
python3 scripts/build.py            # index.html, poems.html, blocks.html, posts/*.html 다시 생성
python3 scripts/build.py --check    # 생성 결과가 커밋된 HTML과 같은지 검사 (다르면 exit 1)
python3 scripts/build.py --out /tmp/site   # 다른 폴더에 생성
python3 scripts/check.py            # 빌드 일치 + 정적 파일 존재 확인
python3 scripts/check.py --against <예전 사이트 폴더>   # 예전 HTML과 구조·텍스트 비교
```

`--check`는 `.github/workflows/build-check.yml`에서 push마다 돌아갑니다.

## 글 데이터 (`content/posts/NN-slug.json`)

```json
{
  "id": 12,
  "slug": "12-subtypes",
  "series": "호기심꽂이",
  "title": "글 제목",
  "nav_title": "이전·다음 화 링크에 쓸 짧은 제목",
  "nav": { "prev": "11-brain-rest", "next": "" },
  "question": "제목 아래 Q. 블록에 넣을 원 질문",
  "date": "2026-12-13",
  "category": "심리 · 믿음 · 삶",
  "tags": ["심리", "신앙"],
  "naver_url": "https://blog.naver.com/bibi0108/...",
  "og_image": "assets/img/12-cover.png",
  "math": false,
  "home": { "order": 0, "image": "assets/img/12-cover.png", "alt": "카드 썸네일 설명", "style": null },
  "content": [ ... ],
  "references": { "summary": "참고한 논문 (3편)", "note": null, "ids": ["steger-2006", "..."] }
}
```

- `content`는 본문 블록의 배열입니다. 블록 세 가지:
  - `{"type": "heading", "text": "1) 소제목"}` → `<h2>`
  - `{"type": "paragraph", "html": "문단. <a href=\"...\">링크</a>처럼 인라인 HTML을 쓸 수 있음."}` → `<p>`
  - `{"type": "figure", "src": "../assets/img/12.png", "alt": "그림 설명", "loading": "lazy", "caption": "그림 아래 설명"}` → `<figure>` (`caption`이 없으면 한 줄로 나갑니다)
- `tags`는 홈 카드에 붙는 큰 갈래 태그입니다. `뇌과학`, `생물학`, `공학`, `언어`, `심리`, `신앙` 중 글에 해당하는 것을 모두 적습니다(보통 2~3개). 홈의 태그 탭과 카드 오른쪽 태그 알약이 이 값을 씁니다. 새 태그를 쓰려면 `scripts/build.py`의 `POST_TAGS`에 색 클래스와 함께 추가합니다.
- `home.order`는 홈 카드 순서입니다. 작을수록 앞에 오고, 새 글을 맨 앞에 두려면 `0`처럼 기존 값(1~)보다 작은 수를 씁니다. `home` 항목 자체를 빼면 홈 카드에 올라가지 않습니다. 지금은 최신순(11화 → 1화)으로 11부터 1까지 매겨져 있습니다.
- `home.style`은 카드 썸네일 `<img>`의 `style` 속성입니다(예: `"object-position: 65% center"`).
- `home.alt`, `figure.alt`는 HTML에 그대로 들어가는 문자열이라 `<`, `&`는 미리 이스케이프해서 넣습니다.
- `nav`를 비워 두면(`""`) 그 방향 링크를 만들지 않고, `nav` 자체를 지우면 회차 순서대로 자동 연결합니다.
- `math`가 `true`면 KaTeX 스크립트와 CSS를 페이지에 넣습니다. 본문 수식은 `\( ... \)` 또는 `$$ ... $$`로 씁니다.

## 시 데이터 (`content/poems.json`)

`poems.html`(시 서랍)의 문구와 시를 담습니다. 시 한 편이 배열의 한 항목입니다.

```json
{
  "slug": "songgot",
  "title": "송곳",
  "date": "2026-12-13",
  "date_label": "2026. 12. 13.",
  "occasion": "새벽 세 시 무렵",
  "align": "left",
  "tilt": 1.8,
  "shift": 0,
  "x": -8,
  "drift": 6.9,
  "float_x": -12,
  "float_y": -14,
  "spin": 1.2,
  "delay": -4.2,
  "col": 5,
  "span": 4,
  "row": 2,
  "justify": "center",
  "size": 1.52,
  "stanzas": [["송곳,"], ["송곳,", "태곳적에는 잠들어 있었을"]]
}
```

- `stanzas`는 연의 배열이고, 연 하나가 줄의 배열입니다. 빈 줄로 연을 나누고, 줄바꿈은 그대로 화면에 나갑니다.
- `align`은 시 본문 정렬입니다(`left` 또는 `right`). 오른쪽 정렬로 쓴 시는 `right`로 둡니다.
- 서랍 안에는 시 제목만 보입니다. `col`(12칸 격자의 시작 칸, 1~12) · `span`(차지하는 칸 수) · `row`(줄) · `justify`(`start`/`center`/`end`)로 데스크톱에서 제목이 놓일 자리를 잡고, `x`(좌우 미세 이동, px) · `shift`(아래로 내려앉는 정도, px)로 자리를 조금씩 어긋나게 합니다. `col`을 빼면 `span`만큼 빈 칸에 자동으로 흐르고, 모바일에서는 한 줄로 차곡차곡 놓입니다.
- `tilt`(기울기, 도) · `size`(제목 글자 크기, rem) · `drift`(한 바퀴 도는 주기, 초) · `delay`(출발 시점, 초)로 제목마다 조금씩 다르게 둥실거립니다.
- `float_x`(좌우로 떠다니는 폭, px) · `float_y`(위아래로 떠다니는 폭, px) · `spin`(떠다니며 흔들리는 기울기, 도)로 유영의 크기와 방향을 정합니다. 음수를 넣으면 반대 방향으로 돕니다. 기본값은 `15` · `-17` · `1.4`이고, 작은 화면에서는 자동으로 0.6배로 줄어듭니다.
- `card_question`은 홈 카드에 붙는 한 줄입니다. 비우면 카드에 제목만 남고 그 줄 자체가 사라집니다(`templates/partials/card.html`의 `{{#question_block}}…{{/question_block}}` 구역 — 값이 비면 템플릿에서 통째로 빠집니다).
- 맨 위의 `eyebrow`, `heading`, `lastmod`가 페이지 문구와 사이트맵 날짜를 정합니다.

## 참고문헌 DB (`data/references.json`)

```json
{
  "references": {
    "steger-2006": {
      "text": "Steger, M. F., Frazier, P., Oishi, S., & Kaler, M. (2006), \"The Meaning in Life Questionnaire: Assessing the presence of and search for meaning in life\", Journal of Counseling Psychology 53(1), 80–93, {0}",
      "links": ["https://doi.org/10.1037/0022-0167.53.1.80"],
      "year": 2006
    }
  }
}
```

- `text`는 화면에 나갈 문헌 표기이고, `{0}`, `{1}` 자리에 `links`의 주소가 링크로 들어갑니다. 링크가 없으면 `links`는 `[]`입니다.
- 글 파일의 `references.ids`에 이 ID를 나열한 순서대로 참고문헌 목록이 만들어집니다. 같은 문헌을 여러 글에서 인용할 때는 같은 ID를 쓰면 됩니다.
- `year`는 정리용 메타데이터입니다.
- 목록 제목(`summary`)에는 편수를 직접 적습니다. 편수를 자동 계산하지는 않습니다.

## 배포

`main`에 push하면 `.github/workflows/deploy.yml`이 자동으로 돕니다.

1. `python3 scripts/build.py`로 페이지를 다시 만듭니다.
2. 결과가 커밋본과 다르면 `Rebuild pages` 커밋으로 되돌려 커밋합니다(`GITHUB_TOKEN` 커밋은 새 워크플로를 부르지 않아 반복되지 않습니다).
3. `index.html`, `poems.html`, `blocks.html`, `posts/`, `assets/`, `style.css`, `sitemap.xml`, `robots.txt`, `.nojekyll`만 `_site`로 모아 GitHub Pages 아티팩트로 올리고 `actions/deploy-pages`로 배포합니다.

그래서 글을 쓸 때는 `content/`·`data/`만 고쳐 push하면 되고, 로컬에서 빌드하지 않아도 됩니다. 빌드 산출물(`index.html`, `poems.html`, `blocks.html`, `posts/*.html`)은 저장소에도 계속 남겨 두어 사이트가 서빙하는 내용을 그대로 볼 수 있습니다. Pages 설정은 `build_type: workflow`입니다(`gh api repos/bibi0108/bibi0108.github.io/pages`). pull request에서는 `build-check.yml`이 커밋본과 소스가 맞는지만 검사합니다.

## 확인

- `python3 scripts/check.py --against <예전 사본>` — 페이지별로 바이트 동일 / 구조 동일 / 텍스트 동일을 표로 보여 줍니다.
- 2026-12-13 리팩토링 때 13쪽 모두 구조·텍스트 동일, 그중 5쪽은 바이트까지 동일했습니다. 나머지는 참고문헌 목록의 줄바꿈·들여쓰기와 `"` · `'` 문자 엔티티 표기만 달랐습니다.
