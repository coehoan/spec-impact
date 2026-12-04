# spec-impact

[English](README.md) · **한국어**

요구사항이 바뀌었을 때 어느 기능을 손봐야 하는지 찾아주는 Codex 스킬입니다. 회의 메모 한 줄이나 기존·개정 명세를 주면 현재 프로젝트에서 해당 동작을 따라갑니다. 서로 직접 호출하지 않아도 같은 DB를 읽거나 이벤트를 주고받는 서비스까지 살펴보고, 각 판단에 파일과 줄 번호를 붙여 사용자의 언어로 내부 보고서를 작성합니다.

## 사용 예시

분석할 프로젝트를 여세요. 이미 문서를 첨부했거나 변경 내용을 대화에서 설명했다면 짧게 요청해도 됩니다.

```text
$spec-impact 이번 변경의 영향 범위 확인해줘.
```

회의에서 나온 요구사항 한 줄로 시작할 수도 있습니다.

```text
$spec-impact 구독을 해지해도 결제한 기간의 마지막 날까지 스캔할 수 있게 하려면 어디를 수정해야 해?
```

### 보고서 예시

[구독 예제 프로젝트](tests/fixtures/subscription)에서는 결제 서비스가 해지 상태를 기록하고, 별도의 스캐너 서비스가 같은 DB 행을 읽습니다. 위 요청을 분석하면 다음과 같은 결과가 나옵니다.

| 판단 | 분석 결과 | 코드 근거 |
|---|---|---|
| 수정 필요 | 스캐너는 이용 만료일을 확인하기 전에 해지 상태라는 이유로 스캔을 거부합니다. 접근 허용 여부를 판단할 때 남은 이용 기간을 반영해야 합니다. | [스캐너 3~8행](tests/fixtures/subscription/scanner/access.py#L3-L8) |
| 검증만 필요 | 결제 서비스는 상태만 갱신하고 기존 만료일을 보존합니다. 해지가 계속 정상적으로 기록되는지 확인하면 됩니다. | [결제 서비스 3~7행](tests/fixtures/subscription/billing/cancel.py#L3-L7) |
| 추가 확인 필요 | 제휴사는 해지 이벤트를 받습니다. 제휴사 소스는 분석 범위 밖이므로, 이벤트를 받는 즉시 이용을 차단하는지는 미확인으로 남깁니다. | [이벤트 발행 7행](tests/fixtures/subscription/billing/cancel.py#L7) · [외부 소비자 등록 10~12행](tests/fixtures/subscription/services.toml#L10-L12) |

AI는 각 기능이 영향을 받는 이유를 설명하고, 내장 Python 도구는 보고서에서 인용한 문구가 실제로 해당 위치에 있는지 검사합니다. 인용이 일치해도 다른 영향 지점을 놓칠 수 있어, 두 가지를 별도로 평가합니다.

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

스킬은 분석할 프로젝트를 읽기 전용으로 살펴보고, 기록은 `~/.spec-impact/projects/<project-id>/`에 저장합니다. 실행할 때마다 보고서를 새로 남기고 현재 구조를 담은 `architecture.md`를 갱신합니다. 다음 분석에서는 관련 기록을 먼저 읽은 뒤, 새로 추가된 배치나 서비스도 포함해 현재 코드를 다시 확인합니다.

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
