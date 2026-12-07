# spec-impact

[English](README.md) · **한국어**

요구사항이 바뀌었을 때 어느 기능을 손봐야 하는지 찾아주는 Codex 스킬입니다. 회의 메모나 기존·개정 명세를 주면 로컬 프로젝트의 직접 호출과 DB·이벤트를 통한 간접 영향까지 추적합니다.

HTML 보고서에는 수정할 곳, 검증할 동작, 추가 확인이 필요한 부분을 다이어그램과 검증한 파일·줄 근거로 보여줍니다. 더 볼 근거가 있는 항목은 별도 근거 화면의 해당 위치로 연결됩니다. 다음 분석에 참고할 Markdown 기록도 함께 저장합니다. 보고서는 기본적으로 채팅 언어를 따르며, 원하는 언어를 따로 요청할 수 있습니다.

핵심 흐름을 먼저 보고 필요할 때 전체 다이어그램을 펼칠 수 있습니다. 화살표를 선택하면 연결된 구성 요소 사이에서 어떤 데이터가 오가는지 확인할 수 있습니다.

## 사용 예시

분석할 프로젝트를 열고 변경 내용을 알려주세요.

```text
$spec-impact 쇼핑몰 무료배송 기준을 상품 합계 5만 원 이상에서 3만 원 이상으로 낮추면 어디를 수정해야 해?
```

문서 버전을 비교하려면 기존 파일과 개정 파일을 함께 첨부하거나 경로를 알려주세요. 텍스트, Markdown, PDF, Excel, PowerPoint, Word를 지원합니다. [지원 형식과 근거 표기](skills/spec-impact/references/evidence-format.md)

### 보고서 예시

결제창과 장바구니가 무료배송 기준을 각각 계산하므로 두 곳을 함께 수정해야 합니다. 영수증은 저장된 배송비 표시를 검증하고, 외부 쇼핑몰은 자체 배송비 기준을 추가로 확인합니다. [쇼핑몰 예제 코드](tests/fixtures/shop)

![결제창 연결선과 수정할 무료배송 기준 줄을 강조한 예제 보고서](docs/images/free-shipping-report-ko.png)

보고서는 `~/.spec-impact/projects/<project-id>/reports/`에 저장됩니다. HTML은 오프라인에서도 열 수 있습니다. [보고서 사용법과 저장 기록](skills/spec-impact/references/report.md)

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

분석할 프로젝트에서 새 Codex 채팅을 열고 `$spec-impact`를 호출하세요. 변경이 여러 로컬 저장소에 걸쳐 있다면 경로를 함께 전달하세요.

## 검증 결과

저장소 최상위 폴더에서 `python -m unittest discover -s tests -v`로 테스트를 실행할 수 있습니다. [평가 결과와 한계](docs/acceptance/2026-12-04-evaluation.md)
