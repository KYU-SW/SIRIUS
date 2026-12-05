# 팀원별 개별 기여

SIRIUS 웹 서비스를 만든 두 팀원의 담당 업무와 근거(PR·커밋)를 나눠 적었습니다.
Git에 남은 기여는 PR·커밋 링크로 확인할 수 있고, Git 밖에서 이뤄진 기여(일정 관리, 문서 관리 등)는 따로 표시했습니다.

| 팀원 | GitHub | 역할 | 한 줄 요약 |
|---|---|---|---|
| **권나윤** | [`knu3146`](https://github.com/knu3146) | `ENG` · `QA` | 웹 서비스 개발 전반과 영상 분류 모델, 외부 검증, 보안·개인정보 보호 구현에 집중했고 일부 문서를 작성했습니다. |
| **김우진** | [`codepilot386`](https://github.com/codepilot386) | `CM` · `PM` | MS Project로 일정·작업을 관리하고 Teams 기반으로 형상관리를 맡았으며, 여러 문서 자료의 작성과 관리를 담당했습니다. |

## 1. 권나윤 — 개발 · 품질 검증

저장소 코드의 대부분을 작성했습니다. 초기 개발은 PR 없이 `main`에 직접 커밋했고, 2026-11-29 이후 작업은 PR 단위로 관리했습니다.

### 담당 기능

| 기능 | 주요 파일 | 근거 |
|---|---|---|
| 웹 서비스 최초 구성(화면·로컬 서버·계정 API·서버 시험) | `index.html`, `js/*`, `server.js`, `api/`, `test/server.test.js` | [`03be742`](https://github.com/KYU-SW/SIRIUS/commit/03be742) |
| 영상 보기(참고용 유형 분류) 모델 학습·데이터 감사, 그룹 분할 교차검증 | `ml/train_*.py`, `ml/audit_dataset.py`, `ml/cross_validate_*.py` | [`0c21c90`](https://github.com/KYU-SW/SIRIUS/commit/0c21c90), [`047f6fd`](https://github.com/KYU-SW/SIRIUS/commit/047f6fd) |
| 기기 안 암호화 보관함(트랜잭션 쓰기)과 자동 검사(CI) | `js/vault.js`, `js/store.js`, `.github/workflows/checks.yml` | [`047f6fd`](https://github.com/KYU-SW/SIRIUS/commit/047f6fd) |
| 로컬 경과관찰 기록과 암호화 백업(`.sirius-followup`) | `js/followup-core.js`, `js/followup-ui.js`, `js/followup-file.js` | [`a01b577`](https://github.com/KYU-SW/SIRIUS/commit/a01b577) |
| 종양 위치 맞춤 시야 검사 | `js/vf-core.js`, `js/vf-map.js`, `js/vf-ui.js` | [`baf527a`](https://github.com/KYU-SW/SIRIUS/commit/baf527a) |
| 익명 기본값·비공개 경로 차단 등 개인정보 보호 | `js/auth-*.js`, `api/_lib.js`, `PRIVACY.md` | [`da9007c`](https://github.com/KYU-SW/SIRIUS/commit/da9007c), [`096d719`](https://github.com/KYU-SW/SIRIUS/commit/096d719) |
| 외부 MRI 코호트 검증(BDNeuro·PitNET·BraTS-MEN) 사전 등록·실행·차트 | `ml/`, `reports/`, `docs/VALIDATION_PLAN.md` | PR [#9](https://github.com/KYU-SW/SIRIUS/pull/9), [#10](https://github.com/KYU-SW/SIRIUS/pull/10) |
| 로컬 서버·메일 인증 API 보안 강화(프록시 신뢰, 인증 시도 제한, 이메일 지문) | `server.js`, `api/`, `test/` | PR [#11](https://github.com/KYU-SW/SIRIUS/pull/11) |
| v0.6–v1.0 모델 학습, 사전 등록 선택 규칙, 예비 외부 테스트 | `ml/`, `reports/`, `scripts/plot_validation.py` | PR [#12](https://github.com/KYU-SW/SIRIUS/pull/12) 및 `eval/v10-hdbet` 브랜치 |

### 작성한 문서

- README 개편(배경·목적·근거), 수막종군·대조군 분류 기준: PR [#4](https://github.com/KYU-SW/SIRIUS/pull/4), [#5](https://github.com/KYU-SW/SIRIUS/pull/5)
- 개인정보 보호 설계와 평가 근거 문서: PR [#7](https://github.com/KYU-SW/SIRIUS/pull/7)
- README 로고·화면 캡처: PR [#8](https://github.com/KYU-SW/SIRIUS/pull/8)
- README 하늘색·네이비 디자인과 새 로고, 그래프 색상 통일

## 2. 김우진 — 프로젝트 관리 · 형상관리 · 문서

### Git 밖의 기여

- **프로젝트 관리:** MS Project로 일정과 작업을 계획하고 진행 상황을 관리했습니다.
- **형상관리:** Teams를 기반으로 산출물과 변경 사항의 형상을 관리했습니다.
- **문서 자료:** 프로젝트의 여러 문서 자료를 작성하고 관리했습니다.

### Git에 남은 기여

| 내용 | 근거 |
|---|---|
| 저장소 생성 | [`ef1cafe`](https://github.com/KYU-SW/SIRIUS/commit/ef1cafe) |
| 2차 수정: 두드리기 버그, 박자 두드리기, 시야 기기 정보 | PR [#1](https://github.com/KYU-SW/SIRIUS/pull/1) |
| 3차 수정: 두드리기 5회 미만 거절, 키보드·잘 쓰는 손 안내 | PR [#2](https://github.com/KYU-SW/SIRIUS/pull/2) |
| 시연 전 수정: 데모 점수 숨김, 소셜 버튼 제거, 분석 서버 실행 버그 | PR [#3](https://github.com/KYU-SW/SIRIUS/pull/3) |
| README를 현재 코드에 맞게 정정(검사 구성, 테스트 수 등) | PR [#6](https://github.com/KYU-SW/SIRIUS/pull/6) |
| README 수정 업로드 | PR [#13](https://github.com/KYU-SW/SIRIUS/pull/13) |
| README 근거 수치를 원문·코드와 대조해 수정 | PR [#14](https://github.com/KYU-SW/SIRIUS/pull/14) |
| 로고 파일 업로드 | PR [#16](https://github.com/KYU-SW/SIRIUS/pull/16) |

## 3. PR 대응표

| PR | 작성 | 내용 |
|---|---|---|
| [#1](https://github.com/KYU-SW/SIRIUS/pull/1) | 김우진 | 2차 수정(두드리기·박자·시야 기기 정보) |
| [#2](https://github.com/KYU-SW/SIRIUS/pull/2) | 김우진 | 3차 수정(5회 미만 거절, 손 안내) |
| [#3](https://github.com/KYU-SW/SIRIUS/pull/3) | 김우진 | 시연 전 수정 |
| [#4](https://github.com/KYU-SW/SIRIUS/pull/4) | 권나윤 | README 개편 |
| [#5](https://github.com/KYU-SW/SIRIUS/pull/5) | 권나윤 | 수막종군·대조군 분류 기준 |
| [#6](https://github.com/KYU-SW/SIRIUS/pull/6) | 김우진 | README 정정 |
| [#7](https://github.com/KYU-SW/SIRIUS/pull/7) | 권나윤 | 배경·개인정보 보호 설계 근거 |
| [#8](https://github.com/KYU-SW/SIRIUS/pull/8) | 권나윤 | 로고·화면 캡처 |
| [#9](https://github.com/KYU-SW/SIRIUS/pull/9) | 권나윤 | 외부 코호트 검증 |
| [#10](https://github.com/KYU-SW/SIRIUS/pull/10) | 권나윤 | 평가 근거 문서 |
| [#11](https://github.com/KYU-SW/SIRIUS/pull/11) | 권나윤 | 로컬 서버·계정 API 보안 강화 |
| [#12](https://github.com/KYU-SW/SIRIUS/pull/12) | 권나윤 | v0.7 보류 데이터 평가(검토 중) |
| [#13](https://github.com/KYU-SW/SIRIUS/pull/13) | 김우진 | README 수정 |
| [#14](https://github.com/KYU-SW/SIRIUS/pull/14) | 김우진 | README 근거 수치 대조·수정 |
| [#16](https://github.com/KYU-SW/SIRIUS/pull/16) | 김우진 | 로고 업로드 |

커밋 기록은 `git log --no-merges --format='%h %an %ad %s' --date=short`로 직접 확인할 수 있습니다.
