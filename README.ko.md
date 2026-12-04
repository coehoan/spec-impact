# spec-impact

[English](README.md) · **한국어**

요구사항이 바뀌었을 때 어느 기능을 손봐야 하는지 찾아주는 Codex 스킬입니다. 회의 메모 한 줄이나 기존·개정 명세를 주면 같은 DB를 읽거나 이벤트를 주고받는 서비스까지 따라가서 사용자의 언어로 HTML 보고서를 만듭니다. 다이어그램에서 영향받는 기능을 누르면 해당 판단과 근거가 된 파일·줄 번호, 코드 발췌를 볼 수 있습니다.

## 사용 예시

분석할 프로젝트를 여세요. 이미 문서를 첨부했거나 변경 내용을 대화에서 설명했다면 짧게 요청해도 됩니다.

```text
$spec-impact 이번 변경의 영향 범위 확인해줘.
```

회의에서 나온 요구사항 한 줄로 시작할 수도 있습니다.

```text
$spec-impact 쇼핑몰 무료배송 기준을 상품 합계 5만 원 이상에서 3만 원 이상으로 낮추면 어디를 수정해야 해?
```

### 보고서 예시

**4만 원어치를 담은 손님**은 지금 배송비 3,000원을 냅니다. 새 기준이면 배송비는 0원입니다. 그런데 결제 계산만 고치면 결제창에서는 무료인데 장바구니에는 여전히 “1만 원 더 담으면 무료배송”이라고 뜹니다. [쇼핑몰 예제 코드](tests/fixtures/shop)

![실제로 생성된 무료배송 보고서의 배송비 흐름 다이어그램과 결제창 코드·줄 번호 근거](docs/images/free-shipping-report-ko.png)

| 어디를 보나 | 판단 | 4만 원 주문에서 확인할 동작과 근거 |
|---|---|---|
| 결제창 | 수정 필요 | 배송비를 3,000원에서 0원으로 바꾸려면 상품 합계와 비교하는 기준을 낮춰야 합니다. [배송비 계산 2~3행](tests/fixtures/shop/checkout.py#L2-L3) |
| 장바구니 | 수정 필요 | 무료배송까지 남은 금액을 별도로 계산합니다. 이 기준도 낮춰야 “무료배송”이 표시됩니다. [장바구니 안내 2~5행](tests/fixtures/shop/cart.py#L2-L5) |
| 주문 영수증 | 검증만 필요 | 결제 때 저장한 배송비를 그대로 표시합니다. 새 주문의 영수증에 0원이 찍히는지 확인합니다. [결제 시 저장 5~8행](tests/fixtures/shop/checkout.py#L5-L8) · [영수증 표시 2~5행](tests/fixtures/shop/receipt.py#L2-L5) |
| 외부 쇼핑몰의 배송비 안내 | 추가 확인 필요 | 외부 쇼핑몰에 보내는 값은 상품 합계뿐입니다. 그쪽 화면에 0원이 뜨는지는 외부 쇼핑몰의 계산 규칙을 확인해야 합니다. [전송 값 1~2행](tests/fixtures/shop/marketplace.py#L1-L2) · [수신처 6~9행](tests/fixtures/shop/services.toml#L6-L9) |

저장된 HTML은 오프라인에서도 브라우저로 열 수 있습니다. 판단 유형별로 목록을 좁히거나 항목을 펼쳐 영향받는 이유, 인용한 원문, 확인할 동작을 살펴보세요. 내장 Python 도구가 저장 시점에 인용을 대조하고, 원문과 일치하지 않으면 해당 근거에 그 이유를 표시합니다.

## Codex에 설치하기

**Python 3.12 이상**이 필요합니다. Windows에 처음 설치할 때는 이 저장소를 내려받고, 저장소 최상위 폴더에서 다음 PowerShell 명령을 실행하세요.

```powershell
$skillsDir = Join-Path $env:USERPROFILE '.agents/skills'
$skillDir = Join-Path $skillsDir 'spec-impact'
if (Test-Path -LiteralPath $skillDir) { throw "Already installed at $skillDir" }

python -m pip install -r ./skills/spec-impact/requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Could not install document readers." }
New-Item -ItemType Directory -Force -Path $skillsDir | Out-Null
Copy-Item -LiteralPath './skills/spec-impact' -Destination $skillDir -Recurse
python (Join-Path $skillDir 'scripts/spec_impact.py') --help
```

마지막 명령에서 `project`, `extract`, `verify`, `save`가 보이면 설치된 도구가 실행된 것입니다. 분석할 프로젝트에서 새 Codex 채팅을 열고 `$spec-impact`를 호출하세요. 다른 로컬 저장소에도 관련 기능이 있다면 그 경로를 함께 전달하세요. 문서 라이브러리 설치와 도구 실행에는 같은 Python을 사용합니다.

## 문서 두 버전 비교하기

기존 파일과 개정 파일을 첨부하거나 경로를 알려주세요. 이름만으로 버전을 구분하기 어렵다면 어느 쪽이 개정본인지 표시하면 됩니다.

```text
$spec-impact 정책_v1.xlsx와 정책_v2.xlsx를 비교해서 이 프로젝트에서 영향받는 부분을 찾아줘.
```

회의 메모, UTF-8 텍스트·Markdown, PDF, Excel(`.xlsx`), PowerPoint(`.pptx`), Word(`.docx`)를 지원합니다. 문서 인용에는 원본 버전과 함께 PDF 페이지, 엑셀 시트·셀 범위, 슬라이드, Word 제목·문단처럼 다시 찾을 수 있는 위치를 남깁니다. 스캔 페이지, 문서에 삽입된 이미지, 암호화된 문서, 구형 Office 파일은 읽을 수 있는 사본이 필요할 수 있습니다. 확인하지 못한 부분은 보고서에 표시합니다. [형식별 근거 표기](skills/spec-impact/references/evidence-format.md)

## 이전 보고서 찾기

스킬은 분석할 프로젝트를 읽기 전용으로 살펴보고, 기록은 `~/.spec-impact/projects/<project-id>/`에 저장합니다. 실행할 때마다 `reports/` 아래에 같은 이름의 `.md`와 `.html`을 저장하고 프로젝트 구조를 담은 `architecture.md`를 갱신합니다. 사용자는 HTML로 결과를 보고, 다음 분석에서는 스킬이 관련 Markdown 기록을 먼저 읽은 뒤 새로 추가된 배치나 서비스까지 확인합니다. 이전 버전에서 한 가지 형식으로만 저장한 보고서도 볼 수 있습니다.

저장된 보고서의 위치는 **분석했던 프로젝트 폴더**에서 다음 명령으로 확인할 수 있습니다.

```powershell
$helper = Join-Path $env:USERPROFILE '.agents/skills/spec-impact/scripts/spec_impact.py'
python $helper project (Get-Location).Path
```

기록 위치를 바꾸려면 `SPEC_IMPACT_HOME`에 분석 대상 밖의 폴더를 지정하세요. 검증 도구는 로컬에서 실행되고, 모델이 소스를 처리하는 방식은 Codex의 모델 제공자 설정을 따릅니다. 보고서는 작업 범위를 판단할 근거를 제공하며, 공수와 일정은 개발자가 산정합니다. [보고서 항목](skills/spec-impact/references/report.md)

## 검증 결과

공개 프로젝트 Click의 변경 전 코드만 제공한 평가에서 스킬은 실제로 수정된 생성자를 찾았습니다. 인용 23개가 모두 원문과 일치했지만, 테스트를 추가할 파일은 다르게 예측했고 릴리스 노트 수정은 놓쳤습니다. 별도의 엑셀 평가에서는 위치만 옮겨진 규칙과 정책 자체가 바뀐 규칙을 구분했습니다. [평가 방법과 상세 결과](docs/acceptance/2026-12-04-evaluation.md)

이 저장소의 최상위 폴더에서 회귀 테스트를 실행할 수 있습니다.

```sh
python -m unittest discover -s tests -v
```
