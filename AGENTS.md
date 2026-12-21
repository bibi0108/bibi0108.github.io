# 작업 안내 (AI·작성자용)

이 문서는 저장소를 고치는 사람과 AI 도구를 위한 작업 규칙입니다. 방문자용 소개는 `README.md`에 있습니다.

## 호기심 공구함 (bibi0108.github.io)

김은모의 호기심꽂이 아카이브. 네이버 블로그(blog.naver.com/bibi0108)에 연재한 글을 정적 HTML로 옮겨 둔 사이트입니다. 화면은 세 코너로 나뉩니다.

- `/` — **본편**. 홈(꽂이)과 호기심꽂이 1~12화, 에니어그램 번외 2편
- `/poems/` — **시 서랍**. 제목 쪽지가 떠 있고, 누르면 시 한 편이 펼쳐집니다 (시 3편)
- `/blocks/` — **질문 블록**. 글마다 남은 꼬리 질문 70개를 네 주제로 나눠 쌓은 곳

주소에는 `.html`이 붙지 않습니다. 글 한 편은 `/posts/<slug>/`이고, 아래 파일은 그 주소를 받쳐 주는 빌드 산출물입니다.

| 주소 | 파일 |
| --- | --- |
| `/` | `index.html` |
| `/poems/` | `poems/index.html` |
| `/blocks/` | `blocks/index.html` |
| `/posts/<slug>/` | `posts/<slug>/index.html` |
| `/poems.html`, `/blocks.html`, `/posts/<slug>.html` | 같은 자리의 리다이렉트 페이지 |

글은 데이터(`content/`, `data/`)로, 페이지 껍데기와 레이아웃은 템플릿(`templates/`)으로 분리되어 있고, `scripts/build.py`가 이 둘을 합쳐 배포용 HTML과 `sitemap.xml`을 만듭니다. 저장소의 `index.html`, `poems/index.html`, `blocks/index.html`, `posts/<slug>/index.html`, `sitemap.xml`과 옛 주소를 받는 `poems.html`·`blocks.html`·`posts/<slug>.html`은 모두 빌드 산출물입니다. 직접 고치지 말고 원본을 고친 뒤 다시 빌드하세요.

옛 `.html` 주소는 지우지 않습니다. 네이버·스레드·댓글에 이미 뿌려진 링크가 그 주소를 가리키므로, `build.py`가 `poems.html` 자리에 `/poems/`로 넘기는 가벼운 페이지(meta refresh + `location.replace` + canonical)를 함께 만듭니다.

## 글을 쓸 때 — 원칙과 융통성

이 사이트의 글이 지켜야 하는 것은 형식이 아니라 **작성자가 쓴 것처럼 읽히는가**입니다. 아래는 그 판단 기준이고, 조항에 없는 경우에는 "이 글에 맞는가"로 판단해 확장하세요.

### 1. 형식은 글에 맞춘다

- **본편 틀은 본편의 것입니다.** 제목 아래 `Q.` 질문, 확인된 근거, 해석, 끝에 접히는 참고문헌. 모든 글을 이 틀에 끼워 맞추지 않습니다.
- **번외(에세이)는 틀을 비웁니다.** `question`과 `card_question`을 비우면 `Q.` 블록과 카드의 질문 줄이 통째로 사라집니다. 배경지식으로 풀어 가는 글에 억지 질문을 만들어 붙이지 마세요.
- **새 코너는 스키마를 구기지 말고 늘립니다.** 시 서랍이 그렇게 들어왔습니다. 코너 하나를 더할 때는 `content/<코너>.json`(데이터) + `templates/<코너>.html`(껍데기) + `templates/partials/…`(조각) + `build.py`의 페이지 함수 + 세 페이지 `nav_links` + `sitemap()` + 옛 주소 리다이렉트(`build.py`의 `outputs()`) + `deploy.yml`의 `git add`·`_site` 목록을 함께 손봅니다(워크플로 파일은 아래 '배포' 참고). 페이지마다 다른 글꼴·스크립트는 `page_head(extra_css=…)`처럼 그 페이지에만 싣습니다.
- **숫자를 손으로 박지 않습니다.** 질문 블록 개수는 `build.py`가 세어 `{total}` 자리에 넣고, 홈의 글 수·태그 개수도 빌드가 셉니다. 문구에 개수를 적어야 하면 `{total}`을 쓰세요.
- **검증은 데이터에 맡깁니다.** 새 필드를 만들면 `build.py`의 `validate()`(또는 `poem_problems()`)에 최소한의 검사를 더합니다. slug 중복, 없는 참고문헌 ID, 없는 이미지, 격자 밖 배치처럼 빌드가 잡을 수 있는 것은 빌드가 잡게 둡니다.

### 2. 문체

목표는 '작성자가 쓴 것처럼 들리는가'입니다. 금지어를 피하는 데서 멈추지 말고, 목록에 없어도 AI가 쓴 것처럼 느껴지면 고칩니다.

- **문장 호흡**
  - 한 문장은 **50자 미만**으로 씁니다. 복문이나 사족을 쉼표로 잇지 말고 두 문장으로 끊습니다.
  - 작성자가 직접 쓴 서론·마무리·신앙 문장과 원문 인용은 50자를 넘어도 그대로 보존합니다.
- **피하는 표현**
  - 대구형: `A가 아니라 B다`, `~하는 게 아니라 ~하는 것이다`, `~보다, ~가 중요하다`, `A도 B도`처럼 딱딱한 짝짓기
  - 습관어: `얹는다`, `~에서는`, `다만`, `지점`, `축`, `자리` 남발, `~로 읽다`, `~둔다`·`~남는다` 반복, 추상적 `~쪽`, `한 ~ 안에서 ~와 ~가 같이`
  - 상투어·번역투: `갈리다`·`핵심을 찌르다`·`몰렸다`·`맞는 부분`·`채점표`·`짝을 냈다`·`짚는다`(지적할 때)·`가리다`(가리키다)·`~야 맞다`·`걸린다`·관용적 `재다/세다`, `앞선 ~`, `같은 ~~인데 ~~~다`, `~보니 ~나왔다` 같은 진행 브리지, 추상적 `막힌다`, `붙-` 남발, 번역투 대명사(`그녀는`, `그가`), 영어 어순 끊어 치기, `, 그리고` 나열
  - 1인칭 감상투: 정보 전달 구간의 `나는 신기하다`, `인상 깊었다`, `이 대목에서 멈칫했다`, `한참 들여다봤다`·`시선이 머물렀다` 같은 감상 묘사
  - 억지 개수 세기를 글의 중심에 두기, 사족·괄호 설명, 임의의 다음 화 예고, `여러분은 ~` 유도 문구
  - 현학적·장황한 표현: `가용성`, `일주기 진폭`, `스코핑 리뷰`, `효과 크기` 같은 딱딱한 말
- **쉬운 과학 용어는 그대로.** `멜라토닌`·`도파민 수용체`·`아데노신 리셉터`·`통증 역치`·`각성도`처럼 쉬운 뇌과학·과학 용어는 풀어 쓰지 않고 그대로 씁니다. 회로는 `누른다`가 아니라 `억제한다`, 뇌의 작동은 `켜진다`보다 `처리한다`·`활성화한다`·`발화한다`처럼 실제 동작을 가리키는 동사로 씁니다. `~셈이다`도 피합니다.
- **정확하게, 지루하지 않게.** 비전공자용이라고 용어를 쉬운 비유로 바꾸지 않습니다. 용어는 제 이름으로 정확히 부르고 처음 나올 때 역할을 한 줄로 붙이며, 원어는 한 번만 괄호로 병기합니다. 영문 논문·용어를 옮길 때는 한국에서 실제로 쓰는 임상·일상 호칭부터 확인합니다(예: `benign nocturnal limb pains of childhood`는 직역한 `소아기 양성 야간 사지통`이 아니라 국내 임상 호칭인 `성장통`으로 쓰고, 필요하면 원어를 괄호로 붙입니다). 중요한 인명은 첫 등장에 풀네임을 써도 됩니다.
- **내주는 달지 않습니다.** 본문에 괄호 내주(`(저자, 연도)`)를 달지 않고 출처는 참고문헌에만 둡니다. 논문 연도는 `2024년 연구에서는`처럼 짧은 주어로 녹입니다.
- **결과보다 해석.** 사유가 앞서는 글은 통계 기호·표본 수를 걷어내고 해석을 앞세웁니다. 메커니즘을 다루는 글에만 쉬운 비율·실험 서술을 남깁니다.
- **척도와 숫자는 양념.** 심리학 척도는 캐해의 양념으로만 쓰고, 개수 프레임을 글의 중심에 두지 않습니다.
- **작성자 몫은 건드리지 않습니다.** 서론·마무리·개인 일화는 작성자가 직접 쓰고, 건넨 문장은 그대로 살립니다. 작성자가 직접 고치거나 네이버에서 다듬은 문장·순서는 절대 덮어쓰지 않고 보존합니다. 일부러 둔 말맛·구어체·비표준 표기(예: `과연히`, `잘잘 소리`, `예민이들`)는 오타로 고치지 말고 먼저 물어봅니다.
- **한 지적은 시리즈 전체의 규칙입니다.** 표현 하나를 지적받으면 그 글만 고치지 말고 같은 계열의 글·초안 전체를 같은 기준으로 찾아 고칩니다.
- **구조물을 먼저 뽑고 고칩니다.** 전체를 다시 쓰는 날은 절 소제목, `마무리하며`, 그림과 캡션, 참고문헌 토글을 목록으로 뽑아 두고 리라이팅 뒤에 하나씩 대조합니다.
- 이모지는 본문에 넣지 않습니다. 제목의 이모지는 됩니다. 낮춤말은 쓰지 않습니다.

### 3. 사실과 출처

- 참고문헌은 원문(저자·연도·DOI·링크)을 대조해 확인된 것만 씁니다. 확인하지 못한 문헌은 넣지 않거나, 넣을 때는 확인하지 못했다고 밝힙니다.
- 다른 AI가 정리해 준 목록·비평은 원문과 대조해 실제 오류만 반영하고, 과한 트집은 거릅니다. 먼저 설명한 연구도 원문 확인 전에는 단정하지 않습니다.
- 인과를 과장하지 않습니다. 상관관계를 인과로, 동물·세포 실험 결과를 사람에게 그대로 옮기지 않습니다.
- 같은 대상의 수치가 서로 다른 셈 기준으로 나오면 기준 차이를 한 줄로 풀어 씁니다. 숫자가 한 문단에 몰리면 대표값 1~2개만 남깁니다.
- 같은 문헌은 `data/references.json`의 같은 ID를 씁니다. 글 파일에는 ID만 나열합니다.
- 배포 전에 참고문헌 원문 대조 검수를 먼저 돌립니다. 발행 뒤에 돌리지 않습니다.

### 4. 순서

- 본문을 확정한 뒤 빌드·검사·배포합니다. 초안 상태로 배포하지 않습니다.
- 네이버 발행본이 먼저 다듬어졌으면 GitHub을 네이버에 맞춥니다. 네이버 라이브 본문이 기준이므로, 문체를 일괄 수정할 때는 네이버본을 먼저 읽고 시작합니다.

## 구조

```
content/
  posts/01-devices.json … 12-restless-legs.json, extra-*.json   글 한 편 = 파일 하나 (14편)
  index.json                                   홈(꽂이) 문구
  poems.json                                   시 서랍 문구와 시 3편
  blocks.json                                  질문 블록 페이지 문구와 블록 70개
data/
  references.json                              통합 참고문헌 DB (ID → 문헌, 228건)
templates/
  post.html  index.html  poems.html  blocks.html       페이지 껍데기
  partials/                                    head·header·footer·카드·질문 블록 카드·필터 버튼·필터 스크립트·시 조각
scripts/
  build.py                                     content + data + templates → HTML
  check.py                                     빌드 결과 검증 (주소 구조·리다이렉트·링크 / 예전 사본과 비교)
index.html  poems/index.html  blocks/index.html  posts/<slug>/index.html   페이지 (커밋 대상)
poems.html  blocks.html  posts/<slug>.html         옛 주소 리다이렉트 (커밋 대상)
sitemap.xml                                          빌드 산출물 (커밋 대상)
style.css  assets/img/  robots.txt  .nojekyll        그대로 서빙되는 정적 파일
```

페이지 안의 내부 링크는 모두 사이트 루트 기준(`/style.css`, `/posts/<slug>/`, `/assets/…`)으로 나갑니다. 글 깊이가 페이지마다 달라도 같은 주소가 통하도록 한 것이니, 템플릿에서는 `../` 대신 `/`로 시작하는 경로를 쓰세요. 글 본문의 그림 경로는 `content/posts/*.json`에 `../assets/img/…`로 적혀 있고, `build.py`가 `asset_path()`로 루트 기준(`/assets/img/…`)으로 올려 내보냅니다.

시 서랍은 조각 셋으로 그려집니다. `partials/poem_note.html`이 서랍에 흩어 놓이는 제목 쪽지, `poem_sheet.html`이 눌렀을 때 펼쳐지는 시 한 편, `poem_script.html`이 쪽지를 눌러 펼치고 앞뒤로 넘기는 동작을 맡습니다. `partials/katex_scripts.html`은 지금 쓰지 않습니다(수식 스크립트는 `build.py`가 `math`인 글에만 직접 넣습니다).

## 빌드

Python 3.9 이상, 외부 패키지 없음. 저장소 루트에서:

```bash
python3 scripts/build.py            # 페이지(poems/, blocks/, posts/<slug>/)와 리다이렉트, sitemap.xml 다시 생성
python3 scripts/build.py --check    # 생성 결과가 커밋된 HTML과 같은지 검사 (다르면 exit 1)
python3 scripts/build.py --out /tmp/site   # 다른 폴더에 생성
python3 scripts/check.py            # 빌드 일치 + 주소 구조·리다이렉트·내부 링크 + 정적 파일 확인
python3 scripts/check.py --against <예전 사이트 폴더>   # 예전 HTML과 구조·텍스트 비교
```

`build.py`는 데이터 검증에 실패하면 (없는 이미지, 없는 참고문헌 ID, `home.order` 중복 등) 페이지를 쓰지 않고 exit 2로 멈춥니다. 커밋 전에는 `--check`나 `scripts/check.py`로 한 번 확인하세요.

## 글 데이터 (`content/posts/NN-slug.json`)

```json
{
  "id": 14,
  "slug": "12-restless-legs",
  "label": "12화",
  "series": "호기심꽂이",
  "title": "잠 못 잔 날, 다리가 시큰거리는 이유",
  "nav_title": "잠 못 잔 날, 다리가 시큰거리는 이유",
  "nav": { "prev": "11-brain-rest", "next": "" },
  "question": "잠을 못 자면 왜 다리가 시큰거리고, 피곤한 날에는 하루 종일 사라지지 않는 근육통이 남을까?",
  "card_question": "",
  "date": "2026-12-15",
  "category": "뇌 · 기억 · 감각",
  "tags": ["뇌과학", "생물학"],
  "naver_url": null,
  "og_image": "assets/img/12-cover-baby-lamb.png",
  "math": false,
  "home": { "order": 1, "image": "assets/img/12-cover-baby-lamb.png", "alt": "카드 썸네일 설명", "style": null },
  "content": [ ... ],
  "references": { "summary": "참고한 자료 (24건)", "note": null, "ids": ["haack-2009", "..."] }
}
```

- `id`는 정렬·검증용 숫자입니다. 지금은 1~14가 겹치지 않게 이어져 있고, 에니어그램 번외가 12·13, 12화가 14입니다. 화면에 보이는 이름은 `slug`(주소)와 `label`이 정합니다.
- `label`을 넣지 않으면 `{id}화`로 나갑니다. 번외는 `"label": "번외 1"`, `"extra": true`를 함께 두어 카드에 `번외` 뱃지를 붙입니다.
- `series`는 글 머리의 `12화 · 호기심꽂이` 자리에 들어갑니다.
- `question`은 제목 아래 `Q.` 블록입니다. 비우면 블록을 만들지 않습니다(번외).
- `card_question`은 홈 카드 아래 한 줄입니다. 비우면 `question`을 대신 쓰고, 둘 다 비면 그 줄이 통째로 사라집니다(`partials/card.html`의 `{{#question_block}}…{{/question_block}}` 구역 — 값이 비면 템플릿에서 빠집니다). 본편 카드의 질문 줄은 보통 `question`을 그대로 씁니다.
- `content`는 본문 블록의 배열입니다. 블록 세 가지:
  - `{"type": "heading", "text": "1) 소제목"}` → `<h2>` (`level`, `class`를 덧붙일 수 있음)
  - `{"type": "paragraph", "html": "문단. <a href=\"...\">링크</a>처럼 인라인 HTML을 쓸 수 있음."}` → `<p>`
  - `{"type": "figure", "src": "../assets/img/12.png", "alt": "그림 설명", "loading": "lazy", "caption": "그림 아래 설명"}` → `<figure>` (`caption`이 없으면 한 줄로 나갑니다)
- `tags`는 홈 카드에 붙는 큰 갈래 태그입니다. `뇌과학`, `생물학`, `공학`, `언어`, `심리`, `신앙` 중 글에 해당하는 것을 모두 적습니다(보통 2~3개). 홈의 태그 탭과 카드 오른쪽 태그 알약이 이 값을 씁니다. 새 태그를 쓰려면 `scripts/build.py`의 `POST_TAGS`에 색 클래스와 함께 추가합니다.
- `home.order`는 홈 카드 순서입니다. 작을수록 앞에 오고, 지금은 최신 글이 1, 가장 오래된 글이 14입니다. 새 글은 기존 값보다 작은 수(0 등)를 주고, 나머지는 빌드 검사에 맞춰 함께 밀어 줍니다. `home` 항목 자체를 빼면 홈 카드에 올라가지 않습니다.
- `home.style`은 카드 썸네일 `<img>`의 `style` 속성입니다(예: `"object-position: 65% center"`).
- `home.alt`, `figure.alt`는 HTML에 그대로 들어가는 문자열이라 `<`, `&`는 미리 이스케이프해서 넣습니다.
- `nav`를 비워 두면(`""`) 그 방향 링크를 만들지 않고, `nav` 자체를 지우면 회차 순서(`id`)대로 자동 연결합니다.
- `naver_url`이 없으면(`null`) 글 머리의 '네이버 블로그 원문 보기' 링크를 만들지 않습니다.
- `math`가 `true`면 KaTeX 스크립트와 CSS를 페이지에 넣습니다. 본문 수식은 `\( ... \)` 또는 `$$ ... $$`로 씁니다.
- `category`는 정리용 값입니다. 지금 화면에는 쓰지 않습니다.

## 시 데이터 (`content/poems.json`)

`poems/index.html`(시 서랍)의 문구와 시를 담습니다. 시 한 편이 `poems` 배열의 한 항목입니다.

```json
{
  "slug": "songgot",
  "title": "송곳",
  "date": "2026-12-13",
  "align": "left",
  "tilt": 1.8,
  "shift": 0,
  "x": -8,
  "drift": 9.8,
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
- `align`은 시 본문 정렬입니다(`left` 또는 `right`). `date`는 시를 쓴 날을 데이터에만 남기는 값으로, 화면에는 나가지 않습니다. 제목 옆 날짜·메모 줄은 두지 않습니다.
- 서랍 안에는 시 제목만 보입니다. `col`(12칸 격자의 시작 칸, 1~12) · `span`(차지하는 칸 수) · `row`(줄) · `justify`(`start`/`center`/`end`)로 데스크톱에서 제목이 놓일 자리를 잡고, `x`(좌우 미세 이동, px) · `shift`(아래로 내려앉는 정도, px)로 자리를 조금씩 어긋나게 합니다. `col`을 빼면 `span`만큼 빈 칸에 자동으로 흐르고, 모바일에서는 한 줄로 차곡차곡 놓입니다.
- `tilt`(기울기, 도) · `size`(제목 글자 크기, rem) · `drift`(한 바퀴 도는 주기, 초) · `delay`(출발 시점, 초)로 제목마다 조금씩 다르게 둥실거립니다.
- `float_x`(좌우로 떠다니는 폭, px) · `float_y`(위아래로 떠다니는 폭, px) · `spin`(떠다니며 흔들리는 기울기, 도)로 유영의 크기와 방향을 정합니다. 음수를 넣으면 반대 방향으로 돕니다. 기본값은 `15` · `-17` · `1.4`이고, 작은 화면에서는 자동으로 0.6배로 줄어듭니다.
- 맨 위의 `eyebrow`, `heading`, `description`, `og_description`, `og_image`, `lastmod`가 페이지 문구와 사이트맵 날짜를 정합니다. (`drawer_label`, `drawer_hint`는 파일에 남아 있지만 지금은 읽지 않습니다.)
- 검증: 시마다 제목·정렬·연이 있어야 하고, 격자 자리(`col + span - 1 ≤ 12`)와 숫자 필드가 맞아야 빌드가 통과합니다.

## 질문 블록 데이터 (`content/blocks.json`)

- `filters`가 필터 버튼의 순서·이름·색입니다(`all` + 공학·뇌·언어·심리 네 주제). 개수는 `build.py`가 `items`를 세어 채웁니다.
- `subtitle`·`description`·`og_description`의 `{total}` 자리에 전체 개수가 들어갑니다.
- `items`의 한 항목:

```json
{
  "weight": "w3",
  "category": "brain",
  "href": "posts/02-brain-ram/",
  "episode": "2화",
  "state": "답 있음",
  "title_html": "방금 들은 전화번호는 왜 앞자리부터 사라질까?",
  "body_html": "블록을 눌렀을 때 보이는 답",
  "ref_id": "cowan-2001"
}
```

- `category`는 `filters`의 값 중 하나여야 하고 `all`은 쓸 수 없습니다. `href`는 그 질문이 들어간 글의 깔끔한 주소(`posts/<slug>/`)이고, 빌드가 실제 글인지 검사합니다. 예전 형식(`posts/<slug>.html`)으로 적어도 빌드가 깔끔한 주소로 바꿔 내보냅니다.
- 설명서 버튼의 목적지는 `ref_id`(참고문헌 DB의 ID, 첫 링크로 감) → `ref_url`(직접 지정) → `href#references` 순으로 정해집니다. `ref_id`를 쓰면 그 글이 해당 ID를 참고문헌에 실제로 갖고 있어야 합니다.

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
- 글 파일의 `references.ids`에 이 ID를 나열한 순서대로 참고문헌 목록이 만들어집니다. 같은 문헌을 여러 글에서 인용할 때는 같은 ID를 씁니다.
- `year`는 정리용 메타데이터입니다.
- 목록 제목(`summary`)에는 편수를 직접 적습니다. 편수를 자동 계산하지는 않습니다.

## 배포

`main`에 push하면 `.github/workflows/deploy.yml`이 자동으로 돕니다.

1. `python3 scripts/build.py`로 페이지를 다시 만듭니다.
2. 결과가 커밋본과 다르면 `index.html`, `poems.html`, `blocks.html`, `posts`, `poems`, `blocks`를 `Rebuild pages` 커밋으로 되돌려 커밋합니다(`GITHUB_TOKEN` 커밋은 새 워크플로를 부르지 않아 반복되지 않습니다). `sitemap.xml`은 이 자동 커밋 목록에 없지만, 아래 단계에서 빌드 결과를 그대로 복사하므로 사이트에는 최신본이 올라갑니다.
3. `index.html`, `poems.html`, `blocks.html`, `posts/`, `poems/`, `blocks/`, `assets/`, `style.css`, `sitemap.xml`, `robots.txt`, `.nojekyll`만 `_site`로 모아 GitHub Pages 아티팩트로 올리고 `actions/deploy-pages`로 배포합니다. `poems`·`blocks` 폴더와 `posts/<slug>/` 폴더를 빠뜨리면 `/poems/`·`/blocks/`·`/posts/<slug>/`가 404가 되니 목록을 같이 고쳐야 합니다.

그래서 글을 쓸 때는 `content/`·`data/`만 고쳐 push하면 되고, 로컬에서 빌드하지 않아도 됩니다. 빌드 산출물(`index.html`, `poems/index.html`, `blocks/index.html`, `posts/<slug>/index.html`, `poems.html`·`blocks.html`·`posts/<slug>.html` 리다이렉트, `sitemap.xml`)은 저장소에도 계속 남겨 두어 사이트가 서빙하는 내용을 그대로 볼 수 있습니다. Pages 설정은 `build_type: workflow`입니다(`gh api repos/bibi0108/bibi0108.github.io/pages`).

**워크플로 파일(`.github/workflows/`)은 저장소 소유자가 GitHub 웹에서 직접 고칩니다.** 자동 커밋에 쓰는 토큰에 워크플로 쓰기 권한이 없어서, 코너를 늘려 `deploy.yml`의 `git add`·`_site` 목록을 바꿔야 하면 그 사실을 보고하고 소유자에게 넘깁니다. 워크플로를 건드리지 않는 커밋(글·템플릿·스크립트·빌드 산출물)은 그대로 push하면 됩니다.

커밋 메시지는 담백하게 남깁니다(`Add post`, `Update post`, `Add poem drawer page`, `Update README and AGENTS`).

## 확인

- `python3 scripts/check.py` — 커밋된 HTML이 `content/`·`templates/`가 만드는 결과와 같은지(지금 34쪽: 페이지 18 + 옛 주소 리다이렉트 16), 페이지가 깔끔한 주소 자리에 있는지, 옛 `.html`이 리다이렉트로만 남아 있는지, 페이지 안의 내부 링크·그림이 모두 실제 파일로 이어지는지 확인합니다.
- `python3 scripts/check.py --against <예전 사본>` — 페이지별로 바이트 동일 / 구조 동일 / 텍스트 동일을 표로 보여 줍니다. 구조와 본문 텍스트가 같으면 exit 0입니다.
- 리팩토링 당시(2026-12-13) 기록: 13쪽 모두 구조·텍스트가 같았고 그중 5쪽은 바이트까지 같았습니다. 나머지는 참고문헌 목록의 줄바꿈·들여쓰기와 `"` · `'` 문자 엔티티 표기만 달랐습니다. 그 뒤 시 서랍·12화·번외가 붙었고, 2026-12-16에 주소를 `.html` 없는 깔끔한 형태로 바꿔 페이지 18쪽과 리다이렉트 16쪽을 합쳐 34쪽이 되었습니다.
- 2026-12-16 주소 전환 확인: `build.py`, `build.py --check`, `check.py`가 모두 통과했고, 로컬 HTTP 서버에 브라우저(Playwright)로 `/`, `/poems/`, `/blocks/`, `/posts/01-devices/`, `/posts/extra-01-enneagram-shackles/`를 열어 콘솔 오류·깨진 그림·실패한 요청이 없고 CSS·시 서랍 모달이 그대로 동작하는 것, 옛 주소 `/poems.html`·`/blocks.html`·`/posts/01-devices.html`이 새 주소로 넘어가는 것을 확인했습니다.
