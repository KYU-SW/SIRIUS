<div align="center">

<!-- 머리 배너: docs/readme/banner.svg (로고 색 하늘색 #9ACFF8 → 네이비 #11254F). 로고 원본은 docs/images/logo.png -->
<img src="docs/readme/banner.svg" alt="SIRIUS 수막종 위치 맞춤 경과관찰 도우미" width="100%" />

<br />

![Web](https://img.shields.io/badge/웹_서비스-로컬_실행-9ACFF8?style=for-the-badge&labelColor=11254F)
![Node.js](https://img.shields.io/badge/Node.js-20+-7AB2E6?style=for-the-badge&logo=nodedotjs&logoColor=white&labelColor=11254F)
![Python](https://img.shields.io/badge/Python-3.11+-5B8FCF?style=for-the-badge&logo=python&logoColor=white&labelColor=11254F)
![PyTorch](https://img.shields.io/badge/PyTorch-EfficientNet--B0-3F6FAE?style=for-the-badge&logo=pytorch&logoColor=white&labelColor=11254F)
![Tests](https://img.shields.io/badge/JS%20tests-230%20passed-2A4F8A?style=for-the-badge&labelColor=11254F)
![Status](https://img.shields.io/badge/status-학습·시연용-1C3A6E?style=for-the-badge&labelColor=11254F)

[**웹 화면**](#️-웹-화면) · [**연구 배경**](#1-연구-배경) · [**연구 목적**](#2-연구-목적) · [**근거**](#3-근거) · [**수치**](#4-근거-자료-수치화) · [**모델 검증**](#4-3-영상-보기참고용-유형-분류-모델-수치) · [**실행 방법**](#-실행-및-개발-안내) · [**팀원**](#-팀원-및-역할)

</div>

> [!WARNING]
> 학습·시연용 프로젝트입니다. 임상 검증된 검사나 진단 도구가 아니며, 분석 결과는 의료 진단이 아닙니다. 갑작스러운 마비·말 어눌함·극심한 두통·급격한 시력 변화가 있으면 웹 서비스 확인을 기다리지 말고 119 또는 응급진료를 이용하세요.

<table>
<tr>
<td width="33%" valign="top">

**🎯 위치 맞춤 자가 체크**

판독지의 종양 위치(6개 + 모름)에 맞춰 시야·빠르게 두드리기·박자 두드리기를 안내합니다.

</td>
<td width="33%" valign="top">

**📈 나의 기준점과 비교**

정상/이상 판정 대신 *처음 측정한 나*와 비교해 나빠진 변화만 보여 주고, MRI 크기 추이와 함께 봅니다.

</td>
<td width="33%" valign="top">

**🔒 서버에 모으지 않는 설계**

이메일 없는 기기 전용 계정, 브라우저 안 AES-GCM 암호화 보관, 영상은 같은 컴퓨터에서만 처리합니다.

</td>
</tr>
</table>

<img src="docs/readme/divider.svg" alt="" width="100%" />

## 🖥️ 웹 화면

<!-- 웹 화면 캡처는 docs/images/ 폴더에 있습니다. 같은 파일명으로 바꿔 넣으면 갱신됩니다. -->

<img src="docs/images/screen-landing.png" alt="SIRIUS 시작 화면" width="100%" />

| 로그인 | 위치·MRI 입력 | 자가 체크 | 진료 요약 |
|:---:|:---:|:---:|:---:|
| <img src="docs/images/screen-login.png" width="200" /> | <img src="docs/images/screen-location.png" width="200" /> | <img src="docs/images/screen-check.png" width="200" /> | <img src="docs/images/screen-summary.png" width="200" /> |
| 이메일 없는 기기 전용 계정 | 판독지 기준 위치·크기·촬영일 | 빠르게·박자 두드리기 · 시야 검사 | 기준점 대비 변화 · 인쇄용 1페이지 |

> 화면의 계정·종양 위치·MRI 크기는 캡처용 가상 데이터입니다. 로컬 서버(`npm start`)에서 실제로 실행해 2026-12-01에 캡처했습니다.

<img src="docs/readme/divider.svg" alt="" width="100%" />

## 1. 연구 배경

**수막종은 가장 흔한 원발성 뇌종양이지만, 상당수는 "바로 치료"가 아니라 "지켜보기"로 관리됩니다.**

- 미국 CBTRUS 최신 보고서(2018–2022년 진단)에서 수막종은 **원발성 뇌·중추신경계 종양의 42.6%**로, 비악성 종양 중 가장 흔합니다.
- 국내 전국 등록 자료(2013년 기준, 11,827명)에서도 **수막종이 37.3%로 1위**였습니다.
- MRI가 보편화되면서 증상 없이 **우연히 발견되는 수막종**이 늘고 있습니다. 중·노년 인구(평균 65세, 5,800명) 대상 MRI 연구에서 우연 발견 빈도는 **약 2.5%**였습니다. 새로 진단되는 수막종의 약 30%는 이렇게 우연히 발견됩니다(Islim 외, 2019).
- 작고 증상 없는 수막종은 보통 **경과관찰(active surveillance)**을 합니다. 유럽신경종양학회(EANO)는 1등급·추정 수막종에 대해 **5년간 매년 MRI, 이후 간격을 두 배로** 늘리는 방식을 권고합니다(근거 등급 4, 전문가 의견 수준).

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'pie1': '#11254F', 'pie2': '#9ACFF8', 'pieStrokeColor': '#ffffff', 'pieOuterStrokeColor': '#5B8FCF', 'pieTitleTextColor': '#11254F', 'pieSectionTextColor': '#ffffff', 'pieLegendTextColor': '#11254F'}}}%%
pie showData
    title 원발성 뇌·중추신경계 종양 중 수막종 비율 (CBTRUS 2018–2022)
    "수막종" : 42.6
    "기타 원발성 종양" : 57.4
```

**문제는 MRI와 MRI 사이의 1년입니다.**

지켜보는 수막종에서 새 증상이 생기는 경우는 **드뭅니다.** 우연 발견 수막종 연구를 모은 메타분석에서, 적극적 모니터링 중 증상이 생길 위험은 합산 **8.4%**였습니다(Islim 외, 2019, 정정본 기준). 하지만 드물다는 것이 없다는 뜻은 아닙니다. 관찰은 **수년** 동안 이어지고, 그 사이 변화가 생겨도 정해진 다음 MRI는 **최대 1년 뒤**입니다.

또 증상이 생긴다면 **종양 위치에 따라 먼저 영향을 받는 기능이 다를 수 있습니다.** 신경해부학적으로 시신경 근처는 시야, 운동 영역 근처는 반대쪽 손 움직임, 후각구 근처는 후각과 관련됩니다. 일반적인 증상 체크리스트로는 "내 종양 위치에서 무엇을 봐야 하는지" 알기 어렵습니다.

마지막으로, 기록이 남지 않으면 진료실에서 변화를 설명할 때 환자의 기억에 의존하게 된다는 것이 저희 팀의 문제 가설입니다. 이 가설은 아직 환자 조사로 확인하지 않았습니다.

> **정리:** SIRIUS는 자주 생기는 증상을 잡는 도구가 아니라, 수년간의 관찰 기간 중 **드물지만 생길 수 있는 변화**를 **위치에 맞춰** 기록해 진료로 가져가는 도구입니다.

### 1-1. 지금 이 문제가 커지는 이유

- **국내 MRI 접근성 확대**: 2018년 10월부터 뇌·뇌혈관 MRI의 건강보험 적용이 확대되어 검사 문턱이 낮아졌습니다([데일리팜, 2018](https://dailypharm.com/user/news/82743)). 검사가 늘어나는 환경에서는 증상 없이 발견되어 "지켜보기"로 관리되는 수막종도 함께 늘어날 수 있습니다.
- **관찰 기간이 길다**: 1등급·추정 수막종은 5년간 매년, 이후 더 긴 간격으로 MRI를 찍습니다. 관찰 기간이 수년 단위로 길어질수록 MRI 사이의 공백도 함께 길어집니다.
- **건강 정보는 민감정보다**: 종양 위치·크기·검사 기록은 「개인정보 보호법」 제23조의 민감정보에 해당합니다. 기록 도구가 필요하지만, 그 기록을 외부 서버에 모으는 방식은 그 자체로 부담이 됩니다.

### 1-2. 기존 방법으로는 무엇이 비는가

| 지금 쓰는 방법 | 한계 | SIRIUS가 채우는 부분 |
|---|---|---|
| 1년 1회 MRI·외래 진료 | 영상 사이 기간의 기능 변화는 환자 기억에 의존 | MRI 사이의 자가 체크를 날짜별로 기록 |
| 병원 시야검사·신경학적 진찰 | 정확하지만 진료 때만 측정, 집에서 반복 불가 | 같은 기기·조건의 반복 측정과 개인 기준점 비교 |
| 일반 증상 일기·건강 앱 | 종양 위치와 무관한 공통 항목, 무엇을 봐야 할지 안내 없음 | 위치(6개 + 모름)·치우친 쪽에 맞춘 검사와 주의할 손 안내 |
| 클라우드 기반 건강 기록 서비스 | 민감정보가 외부 서버에 저장됨 | 이메일 없는 기기 전용 계정, 브라우저 암호화 보관, 외부 전송 없음 |

### 1-3. 대상과 범위

- **대상**: 판독지로 종양 위치를 알고 있고, 의료진과 경과관찰(active surveillance)을 하기로 한 성인 수막종 환자와 보호자.
- **하는 일**: 위치 맞춤 자가 체크, 개인 기준점 대비 변화 표시, MRI 크기 추이와 함께 보기, 진료 요약 작성.
- **하지 않는 일**: 진단, 정상/이상 판정, 치료 결정, 응급 판단, 영상에서 종양 위치·크기 자동 판독.

<img src="docs/readme/divider.svg" alt="" width="100%" />

## 2. 연구 목적

SIRIUS는 **경과관찰 중인 수막종 환자가 MRI 사이의 기간을 기록으로 채울 수 있도록** 돕는 것을 목표로 합니다.

| # | 목적 | SIRIUS에서의 구현 |
|:-:|---|---|
| 1 | **위치 맞춤 자가 체크** | 판독지의 종양 위치(6개 + 모름)를 고르면 그 위치에 맞는 검사(정밀 시야·빠르게 두드리기·박자 두드리기)와 주의할 손을 안내하고, 청력·후각 변화는 증상 기록으로 확인 |
| 2 | **개인 기준점 비교** | 정상/이상 판정이 아니라 *나의 기준점*(두드리기는 처음 2회 평균) 대비 나빠진 변화를 수치·그래프로 표시 |
| 3 | **MRI 추이와 함께 보기** | 사용자가 입력한 MRI 크기(mm)·촬영일과 자가 체크 기록을 같은 타임라인에 표시 |
| 4 | **진료 준비** | 기록을 A4 1페이지 진료 요약과 의사에게 물어볼 질문으로 정리 |
| 5 | **개인정보 보호** | 이메일 없이 기기 전용 계정, 기록은 브라우저에 AES-GCM 암호화 보관, 영상은 로컬에서만 처리 |

> SIRIUS는 진단하거나 치료를 결정하지 않습니다. 위치·크기는 AI가 추정하지 않고 판독지를 보고 사용자가 입력합니다.

### 2-1. 개인정보 보호: 서버에 모으지 않는 설계

SIRIUS는 건강 기록을 "잘 지키는 서버" 대신 **처음부터 서버로 보내지 않는 구조**를 택했습니다.

| 원칙 | 구현 |
|---|---|
| 수집 최소화 | 이름·이메일·생년월일을 묻지 않는 기기 전용 별칭 계정, 증상은 자유 입력 없이 고정 코드 |
| 기기 밖으로 보내지 않기 | 경과관찰·시야 기록은 네트워크 요청 없음, 영상은 같은 컴퓨터(127.0.0.1) 분석 서버로만 |
| 저장 시 암호화 | 계정별 AES-256-GCM 보관함, 백업 파일은 PBKDF2-SHA256 600,000회 + AES-GCM |
| 남기지 않기 | 영상·비밀번호를 로그·파일·오류 응답에 남기지 않음, 나가기·10분 유휴 시 화면·메모리 정리 |
| 사용자가 결정 | 저장·백업·인쇄·기록 교체는 명시적으로 선택할 때만 |

각 원칙을 위협 모델, 구현 파일, 회귀 테스트와 1:1로 연결한 표와 데이터 흐름도는 [개인정보 보호 설계](docs/PRIVACY_BY_DESIGN.md)에 있습니다. 이 항목들은 `npm test`와 Python 테스트로 push·PR마다 자동 확인합니다. 영상 픽셀에 찍힌 이름은 지우지 못하는 등 보호하지 못하는 범위도 같은 문서에 적었습니다.

### 2-2. 보안 강화: 로컬 서버와 계정 API

보낼 데이터를 줄인 데 더해, 남은 통로인 로컬 서버와 (기본 꺼짐) 메일 인증 API도 막았습니다.

| 위협 | 구현 |
|---|---|
| 다른 사이트가 화면·API를 이용 | CSP·COOP·CORP, Host·Origin 검사, API는 `POST` + JSON만 허용 |
| 호출 제한 우회 | 위조 가능한 `X-Forwarded-For`는 프록시를 명시할 때만 신뢰, 제한 기록을 한꺼번에 지우지 않음 |
| 인증번호 무차별 대입 | 티켓 하나당 5회 시도, 인증번호·가입 티켓 종류 구분 |
| 등록부 유출 | 이메일 지문을 서버 비밀키 HMAC-SHA256으로 저장, 비밀 파일은 소유자 전용 권한 |
| 비정상 응답·느린 요청 | 분석 서버 응답 크기·형식 검증, 요청 수신 시간 제한 |

각 항목의 회귀 테스트는 `test/security-hardening.test.js`에 있고, 위협별 대응표는 [개인정보 보호 설계](docs/PRIVACY_BY_DESIGN.md#4-위협--대응--코드--테스트)에 이어서 적었습니다.

<img src="docs/readme/divider.svg" alt="" width="100%" />

## 3. 근거

### 3-1. 지켜보는 수막종이 대부분이다 → 장기 자가 관찰 도구가 필요

- 우연히 발견된 수막종을 추적한 전향적 연구(Delgado-López 외, 2021; 환자 85명·종양 109개, 추적 중앙값 49.3개월)에서 **종양의 86%(109개 중 94개)가 처음 4년간 치료 없이 관찰**되었고, 대부분은 성장 폭이 20% 이내였으며 증상이 생긴 경우는 매우 적었습니다.
- 다른 전향적 장기 추적 연구(Strømsnes 외; 환자 62명·종양 68개, 최장 12년)는 적극적 모니터링을 안전한 1차 관리로 보았고, **코호트의 40% 이상은 성장이 느린 종양이어서 치료 없이 지냈다**고 보고했습니다. 이 연구에서 치료를 받은 환자 중 치료 전에 증상이 생긴 사람은 없었습니다.
- 다만 개인별 성장 속도는 예측하기 어려워 **연속적인 영상 추적이 필요**합니다. → 관찰 기간이 길기 때문에 그 사이를 꾸준히 기록할 도구가 의미를 가집니다.
- **증상 발생은 드뭅니다.** 위 86% 코호트에서 우연 발견 환자 85명 중 신경학적 증상이 생긴 사람은 1명(1.2%)이었습니다. 27개 연구를 모은 메타분석에서는 평균 53개월 동안 989명 중 46명(4.7%)에게 증상이 생겼고(Nakasu 외, 2020; 일찍 치료받은 환자가 많아 실제보다 낮을 수 있음), 다른 메타분석에서 적극적 모니터링 중 증상 발생 위험은 합산 **8.4%**(95% CI 2.8–16.7, 575명 중 69명)였습니다. 원 논문 초록의 8.1%는 저자들의 정정본(2019)에서 8.4%로 수정되었고, 논문 스스로 이 근거의 확실성을 GRADE '매우 낮음'으로 평가했습니다. → SIRIUS는 증상이 자주 생긴다고 가정하지 않습니다. 드물게 생기는 변화를 다음 MRI까지 기다리지 않고 기록해 의료진과 상의할 근거를 남기는 데 목적을 둡니다.

### 3-2. 증상은 위치에 따라 다르다 → "위치 맞춤" 체크가 필요

- 미국 국립암연구소(NCI)는 수막종 증상이 **종양 위치에 따라 달라지며**, 시력 변화·청력/후각 저하·발작·두통 등이 나타날 수 있다고 설명합니다. NCI 자료는 위치별 증상을 짝지어 제시하지 않지만, MSD 매뉴얼 전문가판(2026)은 부위별 증상을 표로 정리합니다. 예를 들어 후각구는 후각 상실, 시상주위·대뇌낫은 주로 반대쪽 다리부터 시작되는 마비·감각 저하, 안장결절은 시력 저하, 사대(clivus)·추체첨부는 보행 장애·사지 실조·뇌신경(V·VII·VIII) 이상과 관련됩니다. SIRIUS의 위치-검사 대응은 이 표를 바탕으로 한 팀의 설계입니다.
- 예를 들어 **안장결절(tuberculum sellae) 수막종**은 전체 수막종의 5~10%이며(Margalit 외, 2013), 62명 환자 분석에서 **첫 증상이 시력 저하인 경우가 87.1%**, 진찰상 **시야 장애가 64.5%**였습니다. 이 자료는 이미 증상이 생겨 수술받은 환자를 분석한 것이므로, 관찰 중인 무증상 환자의 증상 발생률로 해석하지 않습니다. "이 위치에서 증상이 생긴다면 시력·시야로 먼저 나타날 가능성이 높다"는 근거로만 사용합니다.
- 그래서 SIRIUS의 시야 체크는 종양 위치·치우친 쪽에 따라 검사 지도를 바꿉니다(기본 28점, 안장결절 34점 — 집중 구역 3쌍 추가).
- 시상주위·대뇌낫과 대뇌 볼록면 수막종은 **종양 반대쪽 손**의 빠르게 두드리기를 기록합니다. 다만 MSD 표에서 시상주위·대뇌낫 수막종은 보통 **반대쪽 다리**부터 영향을 받으므로, 손 두드리기는 이 위치에서 간접 지표라는 한계가 있습니다(다리 힘·감각 변화는 증상 기록으로 함께 확인).
- 소뇌 부근(소뇌교각) 수막종은 **종양 같은 쪽 손**의 박자 흔들림을 기록합니다. 이 항목은 소뇌의 리듬·협응 기능에 기반한 **팀의 설계 가정**이며(MSD 표의 사지 실조는 소뇌교각이 아닌 사대·추체첨부 항목에 있습니다), 박자 흔들림을 소뇌교각 수막종의 변화 지표로 쓴 직접 근거는 아직 확보하지 못했습니다. 이 위치에서 흔히 보고되는 청력 변화는 증상 기록으로 함께 확인합니다.

### 3-3. 개인 기준점 비교 → 정상 범위가 아닌 "나의 변화"

- 집에서 하는 간단한 체크는 병원 검사의 정상 범위와 직접 비교할 수 없습니다. 대신 **같은 기기·같은 조건에서 자신의 기준점(처음 2회 평균)과 비교**하고, 나빠지는 방향만 변화로 표시하도록 설계했습니다.
- 같은 시야 지도(mapId)·같은 기기로 측정한 기록끼리만 기준선과 비교해, 측정 조건이 달라서 생기는 오차를 줄입니다.
- **유사 분야 근거:** 수막종 환자에서 가정용 자가 체크를 검증한 연구는 아직 찾지 못했습니다. 다만 녹내장 환자의 태블릿 가정 시야검사 연구에서, 환자 20명이 6개월간 매달 집에서 측정한 기록을 병원 검사 2회에 더하자 평가한 눈 38개 중 37개(97%)에서 측정 오차가 줄었고, 검사 완료율은 98.3%였습니다(Jones 외, 2021). 또 태블릿 시야검사 앱(Melbourne Rapid Fields)은 녹내장 환자 60명에서 6개월 동안 병원 시야검사 장비(HFA)와 강한 상관과 좋은 반복 신뢰도를 보였습니다(Prea 외, 2018). 신경질환의 원격 손 기능 평가 연구를 모은 체계적 문헌고찰에서는 **손가락 두드리기 속도**가 가장 많이 평가된 손 기능 영역이었고, 연구의 27%(74개 중 20개)가 스마트폰·태블릿 앱을 사용했습니다(Gopal 외, 2022). SIRIUS는 이 방식을 수막종 경과관찰에 적용하며, 수막종 환자에서의 유효성은 별도 검증이 필요합니다.

<img src="docs/readme/divider.svg" alt="" width="100%" />

### 3-4. (향후 연구) 수막종군과 대조군의 구분 기준

> 이번 프로젝트의 건강인 측정은 MRI 확인 없이 측정 흔들림만 보는 예비 측정이며, 아래 기준은 환자 대상 연구로 확장할 때 적용할 분류안입니다.

연구에서 두 집단을 나눌 때는 **전문의의 뇌 MRI 판독 및 진료기록**을 기준으로 삼습니다. SIRIUS의 자가 체크 점수는 같은 사람의 경과를 비교하는 데 사용합니다.

| 연구 집단 | SIRIUS에서 제안하는 분류 기준 |
|---|---|
| 영상 판독 기반 수막종군 | 전문의가 뇌 MRI에서 수막종에 합당하다고 판독한 경우. 영상 기반 추정 진단으로 기록합니다. |
| 조직 확인 수막종군 | 수술 또는 생검으로 얻은 조직의 병리검사에서 수막종으로 확인된 경우. 조직 확인 여부를 따로 기록합니다. |
| 수막종 미확인 대조군 | 비교에 사용하는 뇌 MRI 판독에서 수막종 소견이 없고, 진료기록에 수막종 진단 이력이 없는 경우. ‘정상’의 범위는 수막종 여부로 한정합니다. |
| 분류 보류 | MRI 판독이나 진료기록을 확인할 수 없거나, 병변의 성격이 불명확한 경우. 전문의 재검토 전에는 어느 군에도 넣지 않습니다. |

EANO 가이드라인은 MRI를 수막종의 추정 진단에 사용하며, 조직을 확보하면 병리학적 확진과 WHO 등급 분류가 가능하다고 설명합니다. Butts 등의 연구는 지역사회 노화 코호트(Mayo Clinic Study of Aging, 2,402명, 평균 77세)의 MRI 판독문을 검색하고 '가능성 있음' 판독은 방사선종양학 전문의가 확인해 수막종군 48명을 선정한 뒤, 같은 코호트에서 나이·성별·교육 수준·검사 경험 횟수를 맞춘 치매 없는 대조군 240명(수막종 1명당 5명)과 비교했습니다. 이 연구는 대조군의 수막종 부재를 MRI로 따로 확인했다고 밝히지 않았으므로, 위 표의 대조군 기준은 SIRIUS가 더 엄격하게 정한 것입니다. 위 표는 두 자료를 바탕으로 정리한 **연구용 분류안**입니다. 내부 모델의 MRI 유형 분류와 웹 자가 체크에는 두 집단을 진단하는 임상 기준값이 설정되어 있지 않습니다.

**논문 출처**

- Goldbrunner R, et al. *EANO guideline on the diagnosis and management of meningiomas*. Neuro-Oncology. 2021;23(11):1821–1834. [doi:10.1093/neuonc/noab150](https://doi.org/10.1093/neuonc/noab150)
- Butts AM, et al. *Neurocognition in individuals with incidentally-identified meningioma*. Journal of Neuro-Oncology. 2017;134(1):125–132. [PMID: 28547588](https://pubmed.ncbi.nlm.nih.gov/28547588/)

<img src="docs/readme/divider.svg" alt="" width="100%" />

## 4. 근거 자료 수치화

### 4-1. 역학·임상 수치 요약

| 구분 | 수치 | 출처 |
|---|---:|---|
| 원발성 뇌·CNS 종양 중 수막종 비율 (미국) | **42.6%** | CBTRUS 2018–2022 (2025 보고서) |
| 원발성 뇌·CNS 종양 중 수막종 비율 (한국) | **37.3%** | 국내 전국 등록 자료 2013 (11,827명) |
| 중·노년 MRI에서 우연 발견 수막종 빈도 | **2.5%** | Bos 외, Radiology 2016 (로테르담 연구, 5,800명, 평균 65세) |
| 새로 진단된 수막종 중 우연 발견 비율 | **30%** | Islim 외, J Neurooncol 2019 |
| 우연 발견 수막종 중 4년간 치료 없이 관찰 | **86%** (종양 109개 중 94개) | Delgado-López 외, Acta Neurochirurgica 2021 |
| 적극적 모니터링으로 치료 없이 지낸 비율 (성장이 느린 종양) | **> 40%** | Strømsnes 외, Neuro-Oncology Practice 2023 (62명, 최장 12년) |
| 적극적 모니터링 중 증상 발생 위험 (합산) | **8.4%** | Islim 외, J Neurooncol 2019 (메타분석, 정정본) |
| 무증상·미치료 수막종의 증상 발생 | **4.7%** (989명 중 46명, 평균 53개월) | Nakasu 외, Neurol Med Chir 2020 (메타분석) |
| 권고 MRI 추적 간격 (1등급·추정) | **매년 × 5년 → 이후 2배** | EANO 가이드라인 2021 (근거 등급 4) |
| 안장결절 수막종의 전체 수막종 중 비율 | **5–10%** | Margalit 외, J Neurol Surg B 2013 (51명 수술 연구) |
| 안장결절 수막종의 첫 증상이 시력 저하 | **87.1%** | Bassiouni 외, Surgical Neurology 2006 (수술 환자 62명) |
| 안장결절 수막종 진찰상 시야 장애 | **64.5%** | Bassiouni 외, Surgical Neurology 2006 (수술 환자 62명) |

### 4-2. SIRIUS 구현·검증 수치

| 항목 | 수치 |
|---|---:|
| 선택 가능한 종양 위치 | **6개 + 모름** |
| 빠르게 두드리기 | **손마다 10초 × 3회** (평균 저장, 5~70회 범위 밖이면 재측정) |
| 박자 두드리기 | **연습 10초 + 손마다 20초** (흔들림 % 기록) |
| 간단 시야 체크 | **한 눈씩 4방향** |
| 정밀 시야 지도 (기본 / 안장결절) | **28점 / 34점** (눈마다) |
| 진료 요약 출력 | **A4 1페이지** |
| JavaScript 회귀 테스트 | **230개 통과** (`npm test`, 2026-12-02 재실행 확인) |
| Python 단위 테스트 | **37개** (모델 검증·개인정보 처리, GitHub Actions에서 실행) |
| 실제 브라우저 검증 화면 | **데스크톱 + 390px 모바일** |

### 4-3. 영상 보기(참고용 유형 분류) 모델 수치

> 이 모델은 진단용이 아닙니다. 아래 숫자는 **어떤 자료에서 · 어떤 지표로** 잰 값인지 함께 읽어야 합니다. 정확도(맞힌 비율)와 macro-F1(유형별 F1의 평균)은 서로 다른 지표입니다.

#### ⭐ 최악 모델 v0.4 vs v1.0 수치 비교

**최악 모델은 v0.4입니다.** 주요 외부 지표 3개(BDNeuro macro-F1, PitNET 축상 뇌하수체 재현율, BraTS-MEN 수막종 재현율)의 평균이 v0.4~v0.9 여섯 버전 중 가장 낮습니다(낮은 순서: v0.4 0.416, v0.5 0.565, v0.8 0.566, v0.6 0.668, v0.9 0.687, v0.7 0.715). v0.4는 지금 웹에서 쓰는 모델이기도 합니다.

**v1.0은 예외 채택 모델입니다(기준 (a) 미달).** 사전 기준 4개 중 내부 교차검증 macro-F1만 0.9884로 기준 0.990에 못 미쳤고, 나머지 3개는 통과했습니다. 결과를 본 뒤 프로젝트 책임자가 예외로 채택했으며, 이 사실을 [선택 기록](reports/model-selection-v10.json)에 그대로 남겼습니다. 웹은 계속 v0.4입니다.

| 지표 | 자료 · 단위 | 최악 모델 v0.4 | v1.0 (예외 채택) | 차이 (v1.0 − v0.4) |
|---|---|---:|---:|---:|
| 내부 교차검증 macro-F1* | 이미지 | 0.931 | 0.988 | **+0.058** (직접 비교 불가) |
| BDNeuro 정확도 | 1,418장 · 이미지 | 0.675 | 결과 대기 | – |
| BDNeuro macro-F1 | 1,418장 · 이미지 | 0.670 | 결과 대기 | – |
| PitNET 축상 뇌하수체 재현율 | 126명 · 환자 | 0.405 | 결과 대기 | – |
| PitNET 관상(보조) 뇌하수체 재현율 | 126명 · 환자 | 0.198 | 결과 대기 | – |
| BraTS-MEN 수막종 재현율 | 943명 · 환자 | 0.172 | 결과 대기 | – |

| v1.0 사전 기준 | 기준 | v1.0 결과 | 판정 |
|---|---|---:|:---:|
| (a) 같은 검증 영상 내부 교차검증 macro-F1 | ≥ 0.990 | 0.9884 ± 0.0045 | ❌ 미달 |
| (b) 학습에서 뺀 MEN-RT 환자(HD-BET 제거본) 수막종 재현율 | ≥ 0.90 | 98.3% (480명) | ✅ |
| (c) 두개골 있는 IXI 정상을 수막종으로 판정한 비율 | ≤ 5% | 0% | ✅ |
| (d) 개발 자료 뇌하수체 검증 영상 재현율 | ≥ 0.95 | 99.3% | ✅ |

![최악 모델 v0.4 vs v1.0](docs/readme/worst-vs-v10.png)

- \* 내부 교차검증은 v0.4(개발 자료 4,425장)와 v1.0(v0.6 풀 fold + MEN-RT HD-BET 제거본)의 자료·분할이 달라 차이를 그대로 성능 향상으로 읽을 수 없습니다.
- v1.0 외부 결과(6번째 비교)는 최종 모델을 고정한 뒤 한 번만 평가하며, 나오는 대로 위 표와 그래프의 "결과 대기" 칸을 채웁니다. 그래프는 `python scripts/plot_validation.py`가 보고서 JSON에서 자동으로 다시 그립니다.
- 외부 수치는 같은 자료를 여러 번 재사용한 예비 외부 테스트이며 독립 검증이 아닙니다. 임상 성능을 뜻하지 않습니다.

**v0.4 vs v0.8 vs v0.9 한눈에 비교** (v0.4 = 현재 웹 모델, v0.8 = 이전 후보, v0.9 = 사전 규칙으로 선택된 최신 후보, **웹 미적용**)

| 구분 | 자료 · 단위 | 지표 | v0.4 (95% CI) | v0.8 (95% CI) | v0.9 (95% CI) | Δ (v0.9 − v0.4) | 목표 0.80 |
|---|---|---|---|---|---|---:|:---:|
| 내부 교차검증* | v0.4: 개발 4,425장 / v0.8·v0.9: v0.6 풀 fold + MEN-RT · 이미지 | macro-F1 (±SD) | 0.931 ± 0.010 | 0.990 ± 0.003 | 0.991 ± 0.003 | (+0.060, 직접 비교 불가) | ✅ |
| 참고용 | 탐색용 테스트 1,376장 · 이미지 | 정확도 | 97.6% | 99.5% | 99.5% | +1.9%p | ✅ |
| 예비 외부 (재사용) | BDNeuro-MRI 1,418장 · 이미지 | 정확도 | 0.675 (0.651–0.699) | 0.863 (0.846–0.880) | 0.863 (0.844–0.880) | +0.188 | ✅ |
| 예비 외부 (재사용) | BDNeuro-MRI 1,418장 · 이미지 | macro-F1 (4유형) | 0.670 (0.646–0.694) | 0.859 (0.841–0.877) | 0.857 (0.837–0.875) | +0.187 | ✅ |
| 예비 외부 (재사용) | PitNET 126명 (축상, 주 분석) · 환자 | 뇌하수체 재현율 | 0.405 (0.323–0.492) | 0.032 (0.012–0.079) | **0.516 (0.429–0.601)** | +0.111 | ❌ |
| 예비 외부 (재사용) | PitNET 126명 (관상, 보조) · 환자 | 뇌하수체 재현율 | 0.198 (0.138–0.277) | 0.341 (0.264–0.428) | **0.151 (0.099–0.224)** | −0.047 | ❌ |
| 예비 외부 (재사용) | BraTS-MEN 943명 (축상) · 환자 | 수막종 재현율 | 0.172 (0.149–0.197) | 0.806 (0.780–0.830)† | **0.687 (0.657–0.716)**† | +0.515 | ❌ |

![v0.4 vs v0.8 vs v0.9 비교 그래프](docs/readme/v04-vs-v09.png)

- \* 내부 교차검증은 v0.4와 v0.8·v0.9의 자료·분할이 달라 v0.4와 직접 비교할 수 없습니다. v0.8과 v0.9는 같은 검증 영상입니다.
- † v0.8·v0.9는 BraTS 2024 MEN-RT 수막종으로 학습했습니다. BraTS-MEN과 같은 영상은 0건이었지만 참여 기관·환자가 겹칠 수 있어, 이 수치는 이전 모델보다 독립성이 약합니다.
- **v0.8은 수막종을 올렸지만 뇌하수체(PitNET 축상)가 무너졌고, v0.9는 뇌하수체를 일부 되찾았지만(0.032 → 0.516) 수막종이 내려갔습니다(0.806 → 0.687).** 한 지표를 올리면 다른 지표가 내려가는 줄다리기가 남아 있습니다.
- **목표인 '주요 지표 모두 0.80 이상'을 만족한 버전은 아직 없습니다.** v0.8·v0.9 모두 웹에 넣지 않습니다.
- 외부 수치는 같은 자료로 여러 후보(v0.5~v0.9)를 다섯 번 비교한 **예비 외부 테스트**이며 독립 검증이 아닙니다.

**지표별 최하점·최고점 버전과 v0.8·v0.9** (v0.4~v0.9 여섯 버전 기준)

| 지표 | 최하점 버전 | v0.8 | v0.9 | 최고점 버전 | 0.80 이상인 버전 |
|---|---|---:|---:|---|---|
| 내부 교차검증 macro-F1* | v0.4 0.931 | 0.990 | 0.991 | v0.6·v0.7 0.993 | 전부 |
| 탐색용 테스트 정확도 (참고용) | v0.4 97.6% | 99.5% | 99.5% | v0.6 99.7% | 전부 |
| BDNeuro 정확도 | v0.4 0.675 | 0.863 | 0.863 | v0.8·v0.9 0.863 | v0.6~v0.9 |
| BDNeuro macro-F1 | v0.4 0.670 | 0.859 | 0.857 | v0.7 0.860 | v0.6~v0.9 |
| PitNET 축상 뇌하수체 재현율 | **v0.8 0.032** | 0.032 | 0.516 | v0.7 0.865 | v0.7만 |
| PitNET 관상 뇌하수체 재현율 | v0.5 0.071 | 0.341 | 0.151 | v0.6 0.659 | 없음 |
| BraTS-MEN 수막종 재현율 | v0.4 0.172 | **0.806**† | 0.687† | v0.8 0.806† | v0.8만 |

- 모든 지표에서 최상인 버전은 없습니다. PitNET 축상과 BraTS-MEN을 동시에 0.80 이상으로 만든 버전도 아직 없습니다.
- \*, † 주석은 위 표와 같습니다.
**전체 버전 보기**

| 구분 | 자료 | 단위 | 지표 | v0.4 (현재 모델) | v0.5 후보 | v0.6 후보 | v0.7 후보 | v0.8 후보 | v0.9 후보 (선택됨) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 모델 선택 기준 | 그룹 5분할 내부 교차검증 (v0.4: 개발 자료 4,425장 / v0.5: 확장 자료 8,582장 / v0.6~v0.9: v0.6 자료 16,886장의 같은 fold로 검증) | 이미지 | macro-F1 | 0.931 | 0.991 | 0.993 | 0.993 | 0.990 | 0.991 |
| 참고용 | 탐색용 테스트 1,376장 (개발 중 여러 번 본 자료) | 이미지 | 정확도 | 97.6% | 99.4% | 99.7% | 99.6% | 99.5% | 99.5% |
| 참고용 | 같은 탐색용 테스트 1,376장 | 이미지 | macro-F1 | 0.973 | 0.993 | 0.997 | 0.996 | 0.994 | 0.994 |
| 예비 외부 테스트 (재사용) | BDNeuro-MRI 잔존 1,418장 | 이미지 | macro-F1 (4유형) | 0.670 | 0.776 | 0.838 | 0.860 | 0.859 | 0.857 |
| 예비 외부 테스트 (재사용) | PitNET 뇌하수체 126명 (축상) | 환자 | 뇌하수체 재현율 | 0.405 | 0.286 | 0.754 | 0.865 | 0.032 | 0.516 |
| 예비 외부 테스트 (재사용) | BraTS-MEN 수막종 943명 (축상) | 환자 | 수막종 재현율 | 0.172 | 0.633 | 0.411 | 0.421 | 0.806† | 0.687† |
| 최종 시험 (계획) | Mendeley 82mtzd8x72 v3 | 이미지 | macro-F1 (4유형) | – | – | – | 실행 안 함 (중복 감사 탈락) | – | – |

- 내부 수치(0.93~0.99)와 외부 수치(0.03~0.87)의 차이가 큽니다. **개발 자료와 다른 기관·형태의 영상에서는 성능이 크게 흔들리며, 일반화는 확인되지 않았습니다.**
- v0.5~v0.9는 아직 웹에 적용하지 않은 후보입니다.
  - v0.6·v0.7은 BDNeuro와 PitNET에서 나아졌지만, BraTS-MEN에서는 수막종 환자의 절반 이상을 신경교종으로 판정했습니다.
  - v0.8은 BraTS-MEN을 0.806까지 올렸지만, 3D 원본 영상의 뇌하수체 종양을 수막종으로 보는 새 쏠림이 생겼습니다(PitNET 축상 0.865 → 0.032).
  - v0.9는 MEN-RT 원본 영상을 빼서 이 쏠림을 줄였습니다(PitNET 축상 0.032 → 0.516). 대신 BraTS-MEN은 0.806 → 0.687로 내려갔고, PitNET 관상은 0.151로 낮습니다.
- 내부 교차검증은 같은 자료·분할 안에서만 비교할 수 있습니다.
  - 확장 자료(8,582장): v0.4 방식(R0) 0.900
  - v0.6 자료(16,886장): v0.5 방식을 같은 fold에서 재학습 0.946
  - v0.6 자료(16,886장): v0.6 0.9927, v0.7 0.9930 (차이는 잡음 수준, 사전 규칙에 따라 v0.7 선택)
  - 같은 검증 영상에서 v0.8 0.9901 (v0.7보다 0.0029 낮지만 사전 허용폭 0.003 안, 빼 둔 MEN-RT 환자 수막종 재현율 99.8% vs v0.7 46.6% → 사전 규칙에 따라 v0.8 선택)
  - 같은 검증 영상에서 v0.9 0.9912 (빼 둔 MEN-RT 환자 수막종 재현율 98.0%, 두개골 있는 IXI 정상을 수막종으로 판정 0% → 사전 규칙 세 가지 모두 통과해 v0.9 선택)
  - 같은 검증 영상에서 v1.0 0.9884 (사전 기준 0.9900에 못 미쳐 미선택, 외부 평가 안 함)
- **깨끗한 최종 시험 결과는 없습니다.** 최종 시험용으로 받은 Mendeley 자료(1,137장)는 사전 등록한 중복 감사에서 탈락했습니다.
  - 847장이 개발 자료와 거의 같았습니다.
  - 남은 289장 중 뇌하수체가 2장뿐이라 유형별 최소 20장 기준을 채우지 못했습니다.
  - 그래서 이 자료로는 예측을 하지 않았습니다([감사 기록](reports/final-holdout-audit.json)).
- **주의:** 위 외부 3개 자료는 v0.5~v0.9 다섯 후보를 비교하는 데 재사용했습니다. v0.6~v0.9의 개선 방향(3D 렌더링, 두개골 제거 영상, MEN-RT 추가·원본 제외)도 이전 외부 결과를 보고 정했습니다. 그래서 외부 자료에 맞춰졌을 위험이 있고, 이 수치는 **독립 검증이 아니라 예비 외부 테스트**입니다.

#### 내부 검증 (모델 선택 기준)

개발 자료 4,425장을 유사 이미지 그룹 단위로 5분할해 비교한 **평균 macro-F1**입니다.

| 모델 | 그룹 5분할 내부 교차검증 macro-F1 | 상태 |
|---|---:|---|
| HOG + SVM | 0.9166 | 전통적 머신러닝 기준선 |
| MobileNet V3 Small (고정 특징) | 0.9210 | 비교 후보 |
| MobileNet V3 Small (미세조정) | 0.9299 | 비교 후보 |
| **EfficientNet-B0 (고정 특징) + 로지스틱 회귀** | **0.9307** | **현재 기본 모델 (v0.4)** |
| SiriusNet 자체 CNN | 0.9326 | 내부 비교용, 미적용 |

- 현재 모델(v0.4)의 **탐색용 테스트 1,376장 정확도는 97.6%**(macro-F1 0.973)입니다. 개발 중 여러 번 본 자료라 참고용이며, **독립 평가나 임상 성능을 뜻하지 않습니다.**
- Figshare 원본 **3,064장 · 233개 환자 그룹**을 감사해 공식 5분할 간 환자 중복 0건을 확인했습니다(정상 클래스가 없어 4유형 독립 평가는 아님).
- 차이가 작은 CNN 후보 사이의 통계적 우위는 단정하지 않습니다. 자세한 내용은 [모델 선택 기록](reports/model-selection.json)과 [학습 작업 기록](TRAINING_PROGRESS.md)을 참고하세요.

**v0.5 후보 (외부 자료 미사용, 내부 교차검증으로만 선택)**: [선택 기록](reports/model-selection-v05.json)

- 학습 자료: 개발 자료 4,425장 + PMRAM 516장 + Brain Cancer MRI 3,641장 = 8,582장. 기존 개발 자료와 외부 BDNeuro 이미지에 대한 중복 감사를 거쳤습니다.
- 확장 자료 그룹 5분할 내부 교차검증 macro-F1
  - v0.4 방식(R0) 0.900
  - 자료만 추가(R1) 0.952
  - 자료 추가 + 영역 증강(R2) 0.937
  - **EfficientNet-B0 전체 미세조정 0.991 ± 0.002 → v0.5 후보로 선택**
- 영역 증강은 학습 이미지로만 설계했고 외부 자료는 보지 않았습니다. 근사 두개골 제거, 강도 재정규화, 확대·축소, 회전, 반전이 포함됩니다.

**v0.6 후보 (외부 자료 미사용, 학습 전 커밋한 기준으로 선택)**: [설정](reports/v06-training-config.json), [자료 기록](reports/v06-training-data.json), [선택 기록](reports/model-selection-v06.json)

- 학습 자료 16,886장: 기존 8,582장 + 아래 3D MRI에서 렌더링한 슬라이스
  - BraTS 2023 성인 신경교종(BraTS-GLI) 500명, 2,499장
  - IXI 정상 T1 581명, 2,905장과 근사 두개골 제거본 2,905장 (CC BY-SA 3.0)
- 렌더링은 외부 3D 코호트와 같은 규칙입니다. BraTS-GLI는 BraTS-MEN과 다른 챌린지 자료이고, 영상 배열이 같은 경우는 0건이었습니다.
- 학습 방식은 v0.5와 같습니다. 유형 균형 가중 손실도 그대로 씁니다. 3D 슬라이스는 피험자 단위로 묶어 같은 fold에 넣었습니다.
- v0.6 자료 그룹 5분할 내부 교차검증 macro-F1
  - v0.5 방식(같은 fold 재학습) 0.946 ± 0.008
  - **v0.6 0.993 ± 0.003 → v0.6 후보로 선택**
- 개발 자료 부분집합만 보면 둘 다 0.985로 같습니다. 차이는 렌더링한 신경교종 슬라이스(정답률 0.63 → 0.99)에서 나왔습니다.

**v0.7 후보 (외부 자료·최종 시험 자료 미사용, 학습 전 커밋한 기준으로 선택)**: [설정](reports/v07-training-config.json), [선택 기록](reports/model-selection-v07.json)

- 목적: v0.6에서 두개골 제거 영상은 신경교종과 정상뿐이었습니다. 그래서 '두개골 제거 종양 = 신경교종'이라는 지름길이 생겼고, v0.7은 이를 없애려고 했습니다.
- 방법: 2D 학습 이미지 8,582장 전부(4유형 모두)에 근사 두개골 제거본을 1장씩 더했습니다. 학습 풀은 25,468장이고, 학습 방식은 v0.6과 같습니다.
- v0.6과 똑같은 fold에서 비교한 macro-F1
  - v0.6 0.9927
  - **v0.7 0.9930 → 사전 규칙(엄격히 높을 것)에 따라 선택**
  - 차이 0.0003은 학습마다 생기는 잡음보다 작습니다. 사실상 동률입니다.
- 검증 이미지의 두개골 제거본에서 v0.7의 macro-F1은 0.978이었고, 수막종을 신경교종으로 판정한 비율은 약 0.5%였습니다.
- 그러나 BraTS-MEN에서는 효과가 거의 없었습니다(수막종 재현율 0.411 → 0.421). 2D 이미지에 근사로 두개골을 제거한 것만으로는 BraTS 3D 전처리 영상과의 차이를 메우지 못한 것으로 보입니다.

**v0.8 후보 (외부 자료 미사용, 학습 전 커밋한 기준으로 선택)**: [설정](reports/v08-training-config.json), [자료 기록](reports/v08-training-data.json), [선택 기록](reports/model-selection-v08.json)

- 목적: v0.7까지 학습 자료의 3D 렌더링 종양은 모두 신경교종(BraTS-GLI)이었습니다. 그래서 '3D 영상 속 종양 = 신경교종'이라는 지름길이 남았고, v0.8은 다른 출처의 3D 수막종을 더해 이를 없애려고 했습니다.
- 추가 자료: BraTS 2024 MEN-RT(방사선치료 계획용 수막종 T1c, CC BY-NC 4.0) 500명
  - 같은 3D 규칙으로 원본 슬라이스 2,471장을 렌더링했습니다.
  - 근사 두개골 제거본은 품질검사를 통과한 1,073장(252명)만 썼습니다. 처음 만든 제거본은 두피가 남거나 뇌가 조각난 경우가 많아, 학습 전에 품질검사 규칙을 정해 다시 만들었습니다.
  - BraTS-MEN 2023 평가 자료와의 중복 감사: 같은 영상 배열 0건, 거의 같은 슬라이스 0건(pHash 후보 797장 모두 픽셀 상관으로 다른 영상 확인). 다만 기관·환자 중복 가능성은 배제할 수 없습니다.
- 학습 풀 29,012장, 학습 방식은 v0.7과 같습니다. MEN-RT는 환자 단위로 fold에 나눴습니다.
- 선택 규칙(학습 점수가 나오기 전에 보완 커밋): (a) 같은 검증 영상의 macro-F1이 v0.7보다 0.003 넘게 낮지 않을 것, (b) 학습에서 뺀 MEN-RT 환자의 수막종 재현율이 v0.7보다 높을 것
  - (a) v0.8 0.9901 vs v0.7 0.9930 → 차이 −0.0029로 겨우 통과. 처음 규칙(엄격히 높을 것)이었다면 탈락
  - (b) v0.8 99.8% vs v0.7 46.6% (500명) → 통과
- 외부 결과: BraTS-MEN 수막종 재현율은 0.421 → 0.806으로 올랐습니다. 하지만 PitNET 축상 뇌하수체는 0.865 → 0.032로 무너졌습니다(126명 중 121명을 수막종으로 판정).
  - 학습 자료에서 두개골을 제거하지 않은 3D 종양 영상이 모두 수막종(MEN-RT 원본)이 되면서, 지름길의 방향이 신경교종에서 수막종으로 바뀐 것으로 보입니다.
- v0.8은 웹에 적용하지 않습니다. BraTS 2024 자료로 학습한 모델이라 비상업적 용도로만 쓸 수 있습니다.

**v0.9 후보 (외부 자료 미사용, 학습 전 커밋한 기준으로 선택)**: [설정](reports/v09-training-config.json), [선택 기록](reports/model-selection-v09.json)

- 목적: v0.8에서 생긴 '두개골이 남은 3D 종양 영상 = 수막종' 지름길을 없애는 것입니다.
- 방법: MEN-RT 원본(두개골 있음) 2,471장을 학습에서 빼고, 품질검사를 통과한 두개골 제거본 1,073장(252명)만 남겼습니다. 이렇게 하면 3D 종양 영상은 모두 두개골 제거 상태(BraTS-GLI 신경교종, MEN-RT 수막종)가 되고, 두개골이 남은 3D 영상은 IXI 정상뿐입니다(v0.7과 같은 상태). 학습 풀 26,541장, 학습 방식은 같습니다.
- 선택 규칙(학습 전 커밋, 보완 없음)과 결과
  - (a) 같은 검증 영상 macro-F1 ≥ v0.7 − 0.003: v0.9 0.9912 → 통과
  - (b) 학습에서 뺀 MEN-RT 환자(두개골 제거본) 수막종 재현율 ≥ 0.90: 98.0% (252명) → 통과
  - (c) 두개골 있는 IXI 정상 검증 영상을 수막종으로 판정한 비율 ≤ 5%: 0% (2,905장 중 0장) → 통과
  - 참고: 학습에서 뺀 MEN-RT 원본 영상의 환자 재현율은 73.8%였습니다.
- 외부 결과: PitNET 축상 뇌하수체는 0.032 → 0.516으로 일부 회복했습니다(수막종 판정 121명 → 41명). 하지만 BraTS-MEN 수막종은 0.806 → 0.687로 내려갔고, PitNET 관상은 0.341 → 0.151로 내려갔습니다(126명 중 93명을 정상으로 판정).
- 목표인 주요 지표 모두 0.80 이상은 달성하지 못했습니다. v0.9도 웹에 적용하지 않으며, 비상업적 용도로만 쓸 수 있습니다.

**v1.0 후보 (미선택: 사전 기준 (a) 탈락, 외부 평가 안 함)**: [설정](reports/v10-training-config.json), [선택 기록](reports/model-selection-v10.json)

- 목적: v0.9의 근사 두개골 제거는 MEN-RT 500명 중 252명만 품질검사를 통과했습니다. v1.0은 검증된 공개 도구 HD-BET 2.0.1(Apache-2.0, 가중치 CC BY 4.0)로 두개골을 제거해, MEN-RT 원본 없이 3D 수막종 자료를 늘리려고 했습니다.
- 결과: 480명, 2,306장이 품질검사를 통과했습니다(v0.9의 두 배 이상). 학습 풀 27,774장, 학습 방식은 같습니다.
- 선택 규칙(학습 전 커밋, 보완 없음)과 결과
  - (a) 같은 검증 영상 macro-F1 ≥ 0.9900: **v1.0 0.9884 ± 0.0045 → 탈락** (fold별 0.9958 / 0.9858 / 0.9872 / 0.9905 / 0.9827)
  - (b) 학습에서 뺀 MEN-RT 환자(HD-BET 제거본) 수막종 재현율 ≥ 0.90: 98.3% (480명) → 통과
  - (c) 두개골 있는 IXI 정상을 수막종으로 판정한 비율 ≤ 5%: 0% → 통과
  - (d) 개발 자료 뇌하수체 검증 영상 재현율 ≥ 0.95: 99.3% → 통과
  - 참고: 학습에서 뺀 MEN-RT 원본 영상의 환자 재현율 82.6% (v0.9 73.8%)
- 사전 규칙대로 v1.0은 선택하지 않았고, 최종 모델 학습과 외부 평가(6번째 비교)도 하지 않았습니다. 결과를 보고 기준을 바꾸지 않았습니다. 따라서 최신 선택 후보는 계속 v0.9입니다.
- 학습 중 PC가 재부팅되어 fold 2부터 같은 설정으로 다시 실행했습니다(fold 1은 저장된 결과 사용).

![내부 검증 그래프](docs/readme/internal-validation.png)

그래프는 `python scripts/plot_validation.py`가 위 보고서 JSON만 읽어 그립니다.

#### 예비 외부 테스트

개발에 쓰지 않은 공개 자료로 해 본 **예비** 외부 테스트입니다. 절차는 다음과 같습니다.

- 모델 파일 해시를 고정했습니다.
- 예측 전에 프로토콜을 커밋했습니다.
- 모델마다 한 번만 평가했습니다.
- 이 자료로 학습, 임계값 조정, 모델 선택은 하지 않았습니다.
- 다만 같은 외부 자료로 v0.5, v0.6, v0.7, v0.8, v0.9를 다섯 번 비교했고, 개선 방향은 이전 외부 결과를 보고 정했습니다. 그래서 이 수치는 독립 검증이 아니며, 비교할수록 외부 자료에 맞춰질 위험이 커집니다.
- v0.8·v0.9는 BraTS 2024 MEN-RT로 학습해 BraTS-MEN과 기관·환자가 겹칠 수 있습니다.
- v0.7용 깨끗한 최종 시험(Mendeley 82mtzd8x72 v3, CC BY 4.0)은 [사전 등록](reports/final-holdout-protocol.json)한 중복 감사에서 탈락해 실행하지 않았습니다(1,137장 중 847장이 개발 자료와 거의 같음).

좋지 않은 수치도 그대로 적습니다. 환자 식별자가 있는 4유형 다기관 코호트로 하는 정식 외부 검증은 아래 "향후 계획"에 남아 있습니다.

![외부 검증 그래프](docs/readme/external-validation.png)

**BDNeuro-MRI (MRI 12K) 잔존 이미지 · 이미지 단위 · 4유형**

| 코호트 | 출처 / DOI | 라이선스 | 단위 | n | 지표 | v0.4 (95% CI) | v0.5 후보 (95% CI) | v0.6 후보 (95% CI) | v0.7 후보 (95% CI) | v0.8 후보 (95% CI) | v0.9 후보 (95% CI) |
|---|---|---|---|---:|---|---|---|---|---|---|---|
| BDNeuro-MRI | Mendeley Data, [10.17632/zwr4ntf94j](https://doi.org/10.17632/zwr4ntf94j) | CC BY 4.0 | 이미지 | 1,418 | 정확도 | 0.675 (0.651–0.699) | 0.781 (0.760–0.802) | 0.840 (0.820–0.859) | 0.860 (0.841–0.877) | 0.863 (0.846–0.880) | 0.863 (0.844–0.880) |
| | | | 이미지 | 1,418 | macro-F1 (4유형) | 0.670 (0.646–0.694) | 0.776 (0.754–0.797) | 0.838 (0.818–0.857) | 0.860 (0.842–0.878) | 0.859 (0.841–0.877) | 0.857 (0.837–0.875) |
| | | | 이미지 | 580 | 신경교종 재현율 | 0.585 (0.544–0.624) | 0.678 (0.639–0.714) | 0.760 (0.724–0.793) | 0.769 (0.733–0.801) | 0.807 (0.773–0.837) | 0.821 (0.787–0.850) |
| | | | 이미지 | 299 | 수막종 재현율 | 0.930 (0.895–0.954) | 0.980 (0.957–0.991) | 0.997 (0.981–0.999) | 0.993 (0.976–0.998) | 0.990 (0.971–0.997) | 0.997 (0.981–0.999) |
| | | | 이미지 | 318 | 뇌하수체 재현율 | 0.415 (0.362–0.470) | 0.632 (0.578–0.683) | 0.736 (0.685–0.781) | 0.811 (0.765–0.851) | 0.752 (0.701–0.796) | 0.730 (0.678–0.775) |
| | | | 이미지 | 221 | 정상 재현율 | 0.941 (0.902–0.965) | 0.996 (0.975–0.999) | 0.986 (0.961–0.995) | 0.986 (0.961–0.995) | 1.000 (0.983–1.000) | 0.986 (0.961–0.995) |

- 결과 파일: [v0.4](reports/external-validation-bdneuro-result.json), [v0.5](reports/external-validation-bdneuro-v05-result.json), [v0.6](reports/external-validation-bdneuro-v06-result.json), [v0.7](reports/external-validation-bdneuro-v07-result.json), [v0.8](reports/external-validation-bdneuro-v08-result.json), [v0.9](reports/external-validation-bdneuro-v09-result.json). 프로토콜: [코호트](reports/external-validation-bdneuro-protocol.json), [v0.5 비교](reports/external-validation-v05-comparison-protocol.json), [v0.6 비교](reports/external-validation-v06-comparison-protocol.json), [v0.7 비교](reports/external-validation-v07-comparison-protocol.json), [v0.8 비교](reports/external-validation-v08-comparison-protocol.json), [v0.9 비교](reports/external-validation-v09-comparison-protocol.json).
- 정확도·macro-F1 CI는 부트스트랩 2,000회이고, 유형별 재현율 CI는 Wilson 구간입니다.
- v0.4는 예측이 수막종으로 쏠렸습니다(수막종 정밀도 0.470). v0.5는 신경교종·뇌하수체를 정상으로 판정하는 경우가 많습니다(정상 정밀도 0.547). v0.6에서도 신경교종을 수막종(78장)·정상(59장)으로, 뇌하수체를 수막종(58장)으로 판정한 경우가 남아 있습니다(수막종 정밀도 0.683). v0.7도 비슷합니다: 신경교종 → 수막종 88장, 신경교종 → 정상 44장, 뇌하수체 → 수막종 36장 (수막종 정밀도 0.704). v0.8: 신경교종 → 수막종 63장, 신경교종 → 정상 49장, 뇌하수체 → 수막종 60장 (수막종 정밀도 0.706). v0.9: 신경교종 → 수막종 56장, 신경교종 → 정상 46장, 뇌하수체 → 수막종 60장 (수막종 정밀도 0.718).
- **환자 단위가 아닙니다.** 환자 ID가 없어 이미지 1장을 1명처럼 취급했으므로, 같은 환자 이미지가 섞여 있다면 CI가 실제보다 좁습니다.
- 출처가 의심스럽습니다. 원본 12,064장 중 10,278장이 Kaggle 개발 자료와 겹쳤습니다. v0.5 학습에 더한 PMRAM·Brain Cancer MRI도 방글라데시 자료라 환자 중복을 확인할 수 없습니다.

**단일 유형 코호트 · 환자 단위** (3D MRI에서 종양 면적이 큰 슬라이스 최대 5장을 사전 규칙대로 렌더링, 환자별 확률 평균)

| 코호트 | 출처 / DOI | 라이선스 | 단위 | n | 지표 | v0.4 (95% CI) | v0.5 후보 (95% CI) | v0.6 후보 (95% CI) | v0.7 후보 (95% CI) | v0.8 후보 (95% CI) | v0.9 후보 (95% CI) |
|---|---|---|---|---:|---|---|---|---|---|---|---|
| PitNET 뇌하수체 (축상, 주 분석) | Sci Data 2025, figshare [10.6084/m9.figshare.27894084](https://doi.org/10.6084/m9.figshare.27894084) | CC BY 4.0 | 환자 | 126 | 뇌하수체 재현율 | 0.405 (0.323–0.492) | 0.286 (0.214–0.370) | 0.754 (0.672–0.821) | 0.865 (0.794–0.914) | 0.032 (0.012–0.079) | 0.516 (0.429–0.601) |
| PitNET 뇌하수체 (관상, 보조 분석) | 같은 자료 | CC BY 4.0 | 환자 | 126 | 뇌하수체 재현율 | 0.198 (0.138–0.277) | 0.071 (0.038–0.130) | 0.659 (0.572–0.736) | 0.500 (0.414–0.586) | 0.341 (0.264–0.428) | 0.151 (0.099–0.224) |
| BraTS-MEN 수막종 (축상) | BraTS 2023 Meningioma, Synapse syn51514055, [arXiv:2305.07642](https://arxiv.org/abs/2305.07642) | CC BY-NC (BraTS 이용 조건) | 환자 | 943 | 수막종 재현율 | 0.172 (0.149–0.197) | 0.633 (0.602–0.663) | 0.411 (0.381–0.443) | 0.421 (0.390–0.453) | 0.806 (0.780–0.830)† | 0.687 (0.657–0.716)† |

† v0.8·v0.9는 BraTS 2024 MEN-RT로 학습했습니다. 같은 영상은 0건이었지만 기관·환자가 겹칠 수 있어 독립성이 약합니다.

- 결과 파일
  - v0.4: [PitNET 축상](reports/external-validation-pitnet-result.json), [PitNET 관상](reports/external-validation-pitnet-coronal-result.json), [BraTS-MEN](reports/external-validation-brats-men-result.json)
  - v0.5: [PitNET 축상](reports/external-validation-pitnet-v05-result.json), [PitNET 관상](reports/external-validation-pitnet-coronal-v05-result.json), [BraTS-MEN](reports/external-validation-brats-men-v05-result.json)
  - v0.6: [PitNET 축상](reports/external-validation-pitnet-v06-result.json), [PitNET 관상](reports/external-validation-pitnet-coronal-v06-result.json), [BraTS-MEN](reports/external-validation-brats-men-v06-result.json)
  - v0.7: [PitNET 축상](reports/external-validation-pitnet-v07-result.json), [PitNET 관상](reports/external-validation-pitnet-coronal-v07-result.json), [BraTS-MEN](reports/external-validation-brats-men-v07-result.json)
  - v0.8: [PitNET 축상](reports/external-validation-pitnet-v08-result.json), [PitNET 관상](reports/external-validation-pitnet-coronal-v08-result.json), [BraTS-MEN](reports/external-validation-brats-men-v08-result.json)
  - v0.9: [PitNET 축상](reports/external-validation-pitnet-v09-result.json), [PitNET 관상](reports/external-validation-pitnet-coronal-v09-result.json), [BraTS-MEN](reports/external-validation-brats-men-v09-result.json)
- 프로토콜: [PitNET](reports/external-validation-pitnet-protocol.json), [BraTS-MEN](reports/external-validation-brats-men-protocol.json). 재현율 CI는 Wilson 구간입니다.
- PitNET은 136명 중 T1과 종양 마스크의 격자가 다른 10명을 사전 규칙대로 제외했습니다.
  - 정상 판정 환자: v0.5 85명 → v0.6 27명 → v0.7 11명 → v0.8 1명 → v0.9 15명 (126명 중, 축상)
  - v0.7은 관상(보조) 분석에서 v0.6보다 나빠졌습니다(0.659 → 0.500).
  - **v0.8은 축상 126명 중 121명을 수막종으로 판정했습니다**(관상은 26명). 두개골을 제거하지 않은 3D 종양 영상이 학습 자료에서 모두 수막종(MEN-RT)이 되면서 생긴 쏠림으로 보입니다.
  - v0.9는 MEN-RT 원본을 빼서 축상 수막종 판정을 41명으로 줄였습니다(뇌하수체 65명, 정상 15명, 신경교종 5명). 관상에서는 126명 중 93명을 정상으로 판정했습니다.
- BraTS-MEN은 944명 중 1명(종양 상하 범위 3 mm 미만)을 제외했습니다. WHO 등급별 환자 재현율은 다음과 같습니다(v0.5 → v0.6 → v0.7 → v0.8 → v0.9).
  - 1등급 0.699 → 0.464 → 0.488 → 0.844 → 0.748 (524명)
  - 2등급 0.790 → 0.586 → 0.541 → 0.898 → 0.834 (157명)
  - 3등급 0.706 → 0.529 → 0.353 → 0.882 → 0.706 (17명)
  - 등급 미상 0.388 → 0.180 → 0.204 → 0.661 → 0.461 (245명; v0.4는 0.06~0.19)
- BraTS-MEN 943명 중 신경교종으로 판정한 환자는 v0.6 547명, v0.7 517명, v0.8 177명, v0.9 287명입니다.
  - v0.6은 두개골 제거 학습 영상이 신경교종(BraTS-GLI)과 정상(IXI)뿐이었습니다. 그래서 같은 BraTS 전처리를 거친 수막종을 신경교종으로 보는 경향이 생긴 것으로 보입니다. 학습 전 설정에 적어 둔 위험이 실제로 나타났습니다.
  - v0.7은 2D 이미지 전 유형에 근사 두개골 제거본을 넣었지만, 이 경향은 거의 줄지 않았습니다.
  - v0.8은 다른 출처의 3D 수막종(MEN-RT)을 넣어 이 경향을 크게 줄였습니다. 다만 같은 BraTS 계열 자료라 기관·환자 중복 가능성이 있습니다.
  - v0.9는 MEN-RT 두개골 제거본만 남기자 이 경향이 일부 되살아났습니다(신경교종 판정 177명 → 287명). v0.8의 BraTS-MEN 개선 중 일부는 원본(두개골 있음) MEN-RT 영상에서 나온 것으로 보입니다.
- 한 유형만 있는 코호트라 재현율만 해석할 수 있고, 오탐·특이도·macro-F1은 알 수 없습니다.
- TCIA Meningioma-SEG-CLASS는 NIH 통제 접근(dbGaP)이라 공개 경로로 받을 수 없어 평가하지 않았습니다.
- 사전 등록한 BRISC 외부 평가는 1,000장 중 860장이 개발 자료와 중복되고, 남은 132장 중 131장이 정상이었습니다. 그래서 4유형 평가를 할 수 없었고 예측도 계산하지 않았습니다.

요약 보고서는 [external-validation.md](reports/external-validation.md)에 있습니다.

#### 향후 계획: 정식 외부 검증

- 개발에 쓰지 않은 기관의 **환자 식별자가 있는 4유형** 다기관 코호트로 환자 단위 검증을 합니다. 조건은 유형별 최소 20명, 사전 등록, 모델 고정입니다.
- 3D MRI 슬라이스와 2D 이미지 사이의 영상 형태 차이를 줄이는 방법을 연구하고, 그 효과를 새로운 독립 자료로 다시 확인합니다.
- 준비한 도구
  - [외부 코호트·환자 단위 검증 계획](docs/VALIDATION_PLAN.md)
  - [사전 등록 프로토콜](reports/patient-level-validation-protocol.json)
  - `ml/evaluate_external_cohort.py`, `ml/patient_eval.py`: 환자 ID 비가역 처리, 환자 단위 집계, 환자 군집 부트스트랩 95% 신뢰구간, 기관별 지표 (`ml/test_patient_eval.py` 9건)


### 참고 문헌

1. *CBTRUS Statistical Report: Primary Brain and Other Central Nervous System Tumors Diagnosed in the United States in 2018–2022.* Neuro-Oncology 27(Suppl 4):iv1–iv66, 2025. [doi:10.1093/neuonc/noaf194](https://doi.org/10.1093/neuonc/noaf194)
2. Dho YS et al. *An Updated Nationwide Epidemiology of Primary Brain Tumors in Republic of Korea, 2013.* Brain Tumor Research and Treatment 5(1):16–23, 2017. [KoreaMed](https://synapse.koreamed.org/articles/1059712)
3. Nakasu S, Nakasu Y. *Natural History of Meningiomas: Review with Meta-analyses.* Neurologia medico-chirurgica 60(3):109–120, 2020. [PMC7073704](https://pmc.ncbi.nlm.nih.gov/articles/PMC7073704)
4. Delgado-López PD et al. *Volumetric growth rate of incidental asymptomatic meningiomas: a single-center prospective cohort study.* Acta Neurochirurgica 163(6):1665–1675, 2021. [doi:10.1007/s00701-021-04815-1](https://doi.org/10.1007/s00701-021-04815-1)
5. Strømsnes TA et al. *Growth dynamics of incidental meningiomas: A prospective long-term follow-up study.* Neuro-Oncology Practice 10(3):238–248, 2023 (온라인 2022).
6. Goldbrunner R et al. *EANO guideline on the diagnosis and management of meningiomas.* Neuro-Oncology 23(11):1821–1834, 2021. [PMC8563316](https://pmc.ncbi.nlm.nih.gov/articles/PMC8563316)
7. Bassiouni H, Asgari S, Stolke D. *Tuberculum sellae meningiomas: functional outcome in a consecutive series treated microsurgically.* Surgical Neurology 66(1):37–45, 2006. [doi:10.1016/j.surneu.2005.11.059](https://doi.org/10.1016/j.surneu.2005.11.059)
8. National Cancer Institute. [Meningioma](https://www.cancer.gov/rare-brain-spine-tumor/tumors/meningioma).
9. Cheng J. *Brain tumor dataset* (Figshare v8). [doi:10.6084/m9.figshare.1512427.v8](https://doi.org/10.6084/m9.figshare.1512427.v8)
10. Bos D et al. *Prevalence, Clinical Management, and Natural Course of Incidental Findings on Brain MR Images: The Population-based Rotterdam Scan Study.* Radiology 281(2):507–515, 2016. [doi:10.1148/radiol.2016160218](https://doi.org/10.1148/radiol.2016160218)
11. Islim AI et al. *Incidental intracranial meningiomas: a systematic review and meta-analysis of prognostic factors and outcomes.* Journal of Neuro-Oncology 142:211–221, 2019. [doi:10.1007/s11060-019-03104-3](https://doi.org/10.1007/s11060-019-03104-3) · 정정본: [doi:10.1007/s11060-019-03237-5](https://doi.org/10.1007/s11060-019-03237-5)
12. Margalit N et al. *Tuberculum Sellae Meningiomas: Surgical Technique, Visual Outcome, and Prognostic Factors in 51 Cases.* Journal of Neurological Surgery Part B: Skull Base, 2013. [PMC3715609](https://pmc.ncbi.nlm.nih.gov/articles/PMC3715609)
13. Jones PR et al. *Glaucoma Home Monitoring Using a Tablet-Based Visual Field Test (Eyecatcher): An Assessment of Accuracy and Adherence Over 6 Months.* American Journal of Ophthalmology 223:42–52, 2021. [PMC7462567](https://pmc.ncbi.nlm.nih.gov/articles/PMC7462567)
14. Prea SM et al. *Six-month Longitudinal Comparison of a Portable Tablet Perimeter With the Humphrey Field Analyzer.* American Journal of Ophthalmology 190:9–16, 2018. [PMID: 29550190](https://pubmed.ncbi.nlm.nih.gov/29550190/)
15. Gopal A et al. *Remote Assessments of Hand Function in Neurological Disorders: Systematic Review.* JMIR Rehabilitation and Assistive Technologies 9(1):e33157, 2022. [PMC8943610](https://pmc.ncbi.nlm.nih.gov/articles/PMC8943610)
16. *Symptoms of Meningiomas by Site* (표). MSD Manual Professional Version, Meningiomas 항목(2026년 5월 개정). [MSD Manuals](https://www.msdmanuals.com/professional/multimedia/table/symptoms-of-meningiomas-by-site)

<img src="docs/readme/divider.svg" alt="" width="100%" />

# 🛠 실행 및 개발 안내

수막종 위치에 맞춰 자가 체크를 기록하고, MRI 크기·기준점과의 변화·진료 질문을 함께 살펴보는 로컬 웹 프로젝트입니다. 기존 MRI 뷰어와 참고용 유형 분류는 영상 보기에서 유지합니다.

## 빠른 시작

Node.js 20 이상을 설치한 뒤 실행합니다. 보안 수정이 지원되는 Nodemailer 10을 사용하기 위한 최소 버전입니다.

```sh
git clone https://github.com/KYU-SW/SIRIUS.git
cd SIRIUS
npm ci
npm start
```

브라우저에서 http://localhost:3000 을 엽니다. Windows에서는 `start.bat` 또는 `mri-reader.code-workspace`를 열고 F5로 실행할 수도 있습니다. 서버는 `127.0.0.1`에만 연결됩니다. 이메일 없이 이 기기 전용 아이디·비밀번호로 가입하고 로그인합니다. 기록은 브라우저에 암호화 보관되며 기기 간 자동 동기화는 하지 않습니다.

`index.html`을 더블클릭(file://)하거나 VS Code Live Server로 열지 마세요. 화면은 뜨지만 `/api`가 없어 학습 모델 분석이 꺼지고 데모 분석만 동작합니다. 반드시 `npm start`, `start.bat`, F5 중 하나로 실행하세요.

시작 화면은 `index.html`입니다. `mri-reader.html`은 이전 단일 파일 데모로 보존한 파일입니다. 현재 기능 수정은 `index.html`, `js/`, `css/`를 기준으로 진행하세요.

## 구성

| 경로 | 역할 |
|---|---|
| `index.html`, `css/style.css` | 현재 화면과 스타일 |
| `js/engine.js`, `js/viewer.js` | 분석 엔진, 이미지 처리와 뷰어 |
| `js/store.js`, `js/auth-*.js` | 브라우저 암호화 저장 및 인증 UI·어댑터 |
| `js/report.js`, `js/render.js`, `js/glossary.js` | 설명, 결과 표시와 용어 사전 |
| `js/config.js`, `js/state.js`, `js/shell.js`, `js/app.js` | 설정·상태·화면 전환·웹 화면 진입 |
| `server.js`, `api/` | 로컬 웹 서버, 메일 인증, 아이디 등록 API |
| `ml/` | EfficientNet 특징 기반 분석 서버, 비교 모델과 재학습 코드 |
| `train/` | 별도 Colab/TensorFlow 학습 노트북과 연결 예제 |
| `scripts/check.mjs`, `test/` | 문법·참조 경로 검사 및 서버 회귀 검증 |

`index.html` 하단 스크립트 순서는 의존 관계가 있으므로 유지하세요. [개발·업로드 안내](CONTRIBUTING.md)를 함께 참고하세요.

## 메일 인증 설정

기본 `auth:local`은 로그인 필수이며 이메일 수집·발송과 비밀키 환경 파일 자동 생성을 사용하지 않습니다. 메일 인증을 명시적으로 활성화한 경우에만 `.env.local`과 인증 암호화 키가 생성됩니다. 직접 준비하려면 `.env.example`을 `.env.local`로 복사하세요.

Gmail 사용 시 아래 항목을 채웁니다. `GMAIL_APP_PASSWORD`는 Google 계정의 앱 비밀번호입니다.

```dotenv
GMAIL_USER=your-address@gmail.com
GMAIL_APP_PASSWORD=your-app-password
```

다른 SMTP 서버를 쓰려면 `SMTP_HOST`, `SMTP_PORT`를 추가합니다. Resend를 사용하려면 Gmail 항목을 비우고 `RESEND_API_KEY`, `MAIL_FROM`을 설정합니다. 제공업체의 발송·도메인 정책을 확인하세요. `AUTH_SECRET`은 서버가 생성한 값을 유지합니다(32자 미만이면 시작 시 경고). `.env.local`은 Git에 올리지 않습니다. 역방향 프록시 뒤에 둘 때만 `TRUST_PROXY=true`를 설정하세요. 그 밖에는 `X-Forwarded-For`를 무시하고 실제 연결 주소로 호출을 제한합니다.

## 선택: Python 분석 서버

기본 분석은 브라우저의 데모 휴리스틱입니다. 학습 모델이 준비되어 있으면 다음 흐름으로 분석합니다.

현재 로컬 기본 모델은 EfficientNet 고정 특징과 MRI 데이터로 학습한 분류 헤드를 사용합니다. 5개 그룹 분할의 평균 macro-F1을 기준으로 선택했습니다. 기존 모델과의 비교 및 평가 한계는 [학습 작업 기록](TRAINING_PROGRESS.md), [모델 선택 기록](reports/model-selection.json)에 있습니다.

```text
브라우저 → /api/analyze → Node.js → 127.0.0.1:5001 Python
```

Python 3.11 이상 환경에서:

```sh
python -m pip install -r ml/requirements.txt
python -m pip install torch==2.15.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu
python ml/infer_server.py
```

Windows에서는 `start-ml.bat`을 사용할 수 있습니다. 웹 서버와 분석 서버를 각각 실행하세요.

현재 실행 모델(`ml/backbone.pth`, `ml/classifier.joblib`)은 저장소에 포함되어 있어 clone 후 위 명령만으로 분석 서버가 켜집니다. 그 밖의 학습 산출물(`*.joblib`, `*.pth` 등)은 Git에서 제외됩니다. 새 후보를 학습하려면 다음 구조의 데이터를 준비하세요. `Training/Testing`과 `glioma/meningioma/pituitary/notumor` 폴더 이름도 지원합니다.

```text
dataset/
  train/{glioma_tumor,meningioma_tumor,pituitary_tumor,no_tumor}/*.jpg
  test/{glioma_tumor,meningioma_tumor,pituitary_tumor,no_tumor}/*.jpg
```

```sh
python ml/train_model.py "path/to/dataset" --output ml/experiments/my-run --source "데이터 출처"
```

후보 모델과 평가 보고서는 별도 실험 폴더에 생성되며 기본 모델을 자동으로 덮어쓰지 않습니다. 검토 후 `python ml/promote_model.py ml/experiments/my-run`으로 활성화하면 기존 모델을 백업합니다. 모델 종류에 따라 필요한 라이브러리 버전과 가중치 해시를 확인합니다. Python 서버에 연결할 수 없으면 웹 서비스는 데모 분석으로 돌아갑니다. [Colab 학습 안내](train/README.md)는 별도의 TensorFlow 연결 예제입니다.

## 검사

```sh
npm run check
npm test
npm run test:count   # README의 테스트 수가 실제 결과와 같은지 확인
python -m unittest discover -s ml -p "test_*.py"
```

첫 명령은 JavaScript 문법과 화면의 스크립트 경로를 확인합니다. 두 번째는 별도 임시 폴더에서 웹 서버를 실행해 화면·상태 API·비공개 경로 차단·잘못된 URL 처리를 검사합니다. 실제 메일 발송과 학습 모델 추론, 브라우저 화면 전체 동작은 별도 확인이 필요합니다.

## 데이터와 배포 범위

- MRI는 브라우저에서 처리하며 Python 분석을 켜면 같은 컴퓨터의 분석 서버에도 전달됩니다.
- 회차 기록은 브라우저에 암호화해 보관합니다. 계정·기록은 브라우저에 종속되며 복구 키 관리가 필요합니다.
- 메일 인증은 외부 메일 제공업체를 이용합니다. 브라우저 TTS의 외부 통신 여부는 사용 음성에 따라 다릅니다.
- `data/`의 등록 정보, 환경변수, 학습 데이터, 백업, 의존성 폴더는 업로드 대상에서 제외합니다.
- 현재는 로컬 실행을 기준으로 합니다. GitHub 업로드만으로 웹 서비스가 배포되지는 않습니다. 서버 배포 시 등록부 영속 저장소, 호출 제한, Python 프로세스 운영 및 이미지 전송 안내를 별도로 설계해야 합니다.

## 클로드로 수정한 뒤 반영하기

클로드가 이 저장소의 로컬 파일을 수정하면 그 변경을 Git으로 확인하고 커밋·푸시하세요. 파일을 저장하는 것만으로 GitHub가 자동 갱신되지는 않습니다.

```sh
git status
npm run check
npm test
git add -A
git diff --cached --stat
git commit -m "변경 내용을 설명"
git push origin main
```

다른 컴퓨터 또는 GitHub에서도 수정했다면 로컬 작업을 시작하기 전에 깨끗한 작업 폴더에서 `git pull --ff-only`로 동기화하세요. 충돌이 생기면 강제 푸시하지 말고 변경을 비교해 병합하세요.

## 재현 가능한 추가 학습

현재 서비스 모델을 덮어쓰지 않고 후보 모델을 별도 디렉터리에 학습할 수 있습니다.

```sh
python ml/audit_dataset.py datasets/brain-tumor-7023 --output datasets/audit-7023.json
python ml/train_candidates.py datasets/brain-tumor-7023 --output ml/experiments/new-run --source masoudnickparvar/brain-tumor-mri-dataset --audit datasets/audit-7023.json
```

감사 파일을 지정하면 pHash 거리 4 이하의 유사 이미지를 학습·테스트 사이에서 제외하고, 학습·검증도 유사 이미지 그룹 단위로 나눕니다. 모델은 검증 macro-F1로 선택합니다. 환자 식별자가 없는 공개 이미지이므로 환자 단위 독립성은 보장하지 못합니다. 같은 테스트를 여러 실험에서 다시 본 결과는 탐색 결과로 구분해야 합니다.

후보를 기존 모델과 분리해 실행하려면 PowerShell에서:

```powershell
$env:MODEL_DIR = 'C:\neuro\ml\experiments\new-run'
.\.venv\Scripts\python.exe ml/infer_server.py
```

`MODEL_DIR`에는 해당 실험의 모델 파일과 메타데이터가 함께 있어야 합니다. 기본 웹 서비스와 연결하려면 기존 분석 서버를 종료하고 후보 서버를 실행하세요. `start-ml.bat`은 프로젝트의 `.venv`가 있으면 우선 사용합니다.

`ml/train_transfer.py`는 MobileNet 또는 EfficientNet의 고정 특징으로 분류 헤드를 학습하고, `ml/train_finetune.py`는 MobileNet의 마지막 층도 미세조정합니다. 후보 선택에 사용하는 그룹 분할은 실험 보고서에 기록해 다른 모델에도 동일하게 적용합니다. 원본 영상·가상환경·가중치·전체 실험 산출물은 Git에 포함하지 않습니다.

## 추가 데이터 조사

Kaggle의 MRI 12K·PMRAM·Brain Cancer MRI와 BRISC 평가 자료를 내려받아 기존 개발 자료와의 중복을 조사했다. 후보별 구성과 실제 잔존 수는 [데이터 조사 보고서](reports/dataset-candidates.md)에 기록했다. MRI 12K는 네 유형 총 1,418장이 중복 감사 후 남았지만, 환자 단위 독립성이나 회전·크롭 증강 중복을 검증한 결과는 아니다. 이 자료로 모델을 추가 학습하지 않았고, 2026-12-01에 사전 등록 프로토콜에 따라 고정 모델의 이미지 단위 외부 평가만 한 번 수행했다(위 "외부 검증" 참고).

일반 후보 검사는 아래와 같이 재현한다. 경로와 원 게시물은 내려받은 자료에 맞게 지정한다.

```sh
python ml/audit_candidate.py --dataset datasets/new-candidate --references datasets/audit-7023.json datasets/audit-sartaj.json --source https://www.kaggle.com/datasets/OWNER/DATASET --output datasets/candidate-audit.json --summary reports/candidate-audit.json
```

후보 유사 이미지 그룹 전체가 기존 자료에 연결되는지도 확인한다. 이미지별 경로·해시가 들어간 전체 감사 파일과 원본 영상은 Git에 포함하지 않는다.

## 개인정보 보호 기본값

기본 실행은 이메일을 수집하지 않는 기기 전용 로그인이다. 계정별 비밀번호로 잠근 암호화 보관함에 사용자가 선택한 기록을 저장한다. 외부 메일 및 서버 계정 API는 기본 비활성화하고, 영상은 이 컴퓨터의 분석 서버에서만 처리한다. 영상에 찍힌 이름·환자번호는 자동으로 지워지지 않는다. 기존 계정의 보관 범위와 설정 변경 방법은 [개인정보 보호 동작](PRIVACY.md)을 확인한다. 설계 원칙·위협 모델·테스트 대응표는 [개인정보 보호 설계](docs/PRIVACY_BY_DESIGN.md)에 정리했다. 변경 후에는 로컬 서버를 재시작하고 페이지를 새로고침한다.

## 자동 검사

GitHub의 [Code checks](https://github.com/KYU-SW/SIRIUS/actions) 워크플로는 push와 pull request에서 JavaScript 문법·회귀 테스트 및 Python 테스트를 실행합니다. 실제 MRI 데이터를 사용하지 않으며, 모델의 임상 성능을 검증하는 검사도 아닙니다.

Windows 실행 스크립트는 프로젝트 `.venv`를 우선 사용합니다. `start.bat`은 로컬에 준비된 `.runtime/node/node.exe`가 있으면 사용하고, 없으면 설치된 Node.js를 찾습니다. 이 로컬 실행 파일 역시 Git에서 제외합니다.

## 공유 산출물
- 실행 모델: `ml/backbone.pth`, `ml/classifier.joblib`. 파일 무결성은 [모델 해시 목록](reports/model-artifacts.json)을 참고하세요.
- 과거 RF 기준선과 Sirius ONNX 후보도 보존했습니다. 후보 ONNX는 현재 서버의 기본 모델이 아닙니다. [과거 후보 결과와 한계](ml/candidates/sirius_cnn_v1/README_KO.md)를 확인하세요.
- [3분 발표 Word](deliverables/NEURIA/NEURIA_3minute_presentation_20261030.docx), [PDF](deliverables/NEURIA/NEURIA_3minute_presentation_20261030.pdf): 2026-10-30 기준 스냅샷입니다.
- [원본 Figshare 환자 그룹 감사](reports/figshare-patient-audit.json): 3,064장·233개 환자 그룹, 공식 5분할 간 환자 중복 0건. 정상 클래스가 없고 기존 개발 데이터와 출처가 겹치므로 새로운 독립 4클래스 평가가 아닙니다.

원본 MAT 감사는 `pip install -r ml/requirements-data.txt` 후 `python ml/audit_patient_groups.py --source datasets/figshare-original --output datasets/figshare-original/patient-audit.json --summary reports/figshare-patient-audit.json`으로 실행합니다. 원본 파일과 Figshare API 메타데이터 `source.json`이 필요합니다. 환자 그룹별 상세 목록은 공개하지 않습니다.

원본 MRI, 이미지별 목록·예측 배열, 비밀 설정, 실행 환경, 중간 체크포인트와 문서 검수 이미지는 공개 저장소에서 제외합니다.

추가 Sirius 5분할 비교가 완료됐으며 평균 macro-F1은 0.93255입니다. [최종 집계](reports/sirius-grouped-cross-validation.json)를 공개합니다. 이는 내부 에폭 선택용 비교이며, 활성 EfficientNet 모델을 자동 교체하지 않았습니다.

## 위치 맞춤 자가 체크 사용 흐름

1. 이 브라우저에서 쓸 별칭 아이디와 비밀번호로 가입하고 복구 키를 안전하게 보관합니다. 이메일 인증이나 익명 진입은 없습니다.
2. 판독지에서 확인한 종양 위치를 목록에서 고르고 크기(mm), 촬영일, 다음 MRI 예정일을 입력합니다. 위치를 모르면 모름을 선택합니다. AI가 위치나 크기를 자동 판독하지 않습니다.
3. 위치에 맞춰 안내되는 빠르게 두드리기·박자 두드리기·정밀/간단 시야·자가 기록을 수행합니다. 같은 기기와 조건에서 비교하세요. 직접 측정은 병원 검사를 대신하지 않습니다.
4. 기준점과의 수치 변화와 MRI 추이를 함께 보고 진료 요약을 인쇄합니다. 정상/이상이나 치료 결정을 자동 판정하지 않습니다.
5. 로그아웃하면 세션을 잠급니다. 다음 로그인 때 같은 브라우저에 남아 있는 암호화 기록을 복원합니다. 브라우저 데이터를 지우면 복구 키만으로 기록을 되살릴 수 없습니다.

시야 기록(정밀 시야검사)은 경과 관찰의 종양 위치·치우친 쪽으로 검사 지도를 정합니다(`js/vf-map.js`). 기본 `base-v1` 28점/14쌍, 안장결절 `sellar-mid-v1`·`sellar-left-v1`·`sellar-right-v1` 은 눈마다 34점(집중 구역 3쌍 추가), 예전 기록은 `legacy-30` 으로 읽습니다. 기록마다 mapId·점 목록을 저장하고 같은 지도 기록끼리만 기준선과 비교하며, 결과는 계정 암호화 보관함에 자동 저장됩니다. 화면 숫자는 ‘앱 점수’(0~30)로 표시합니다. 기존 `.sirius` 암호화 파일은 백업용으로 보존합니다. 파일 비밀번호와 계정 비밀번호는 다른 역할입니다. 카메라 자동 진단, 음성의 외부 전송, 새 환자 데이터 수집이나 자동 학습은 하지 않습니다.

복구 키가 없으면 비밀번호 재설정으로 기록을 복호화할 수 없습니다. 갑작스러운 마비·말 어눌함·얼굴 처짐·극심한 두통·급격한 시력 변화 등은 웹 자가 체크를 기다리지 말고 119 또는 응급진료를 이용하세요.

경과 관찰의 백업 화면에서 별도 비밀번호로 암호화한 `.sirius-followup` 파일을 내려받을 수 있습니다. 이 파일에는 경과관찰 기록이 들어가며 계정 자격증명이나 원본 영상은 포함하지 않습니다. 불러오기는 복호화한 미리보기를 확인하고 명시적으로 동의한 뒤 현재 경과관찰 기록 전체를 교체합니다. 다른 사람의 기록을 섞지 마세요. 기존 고급 시야 도구의 `.sirius` 파일과는 서로 다른 형식입니다.

여러 탭에서 같은 계정을 수정하면 최신 기록을 덮어쓰지 않도록 이전 탭을 잠급니다. 저장에는 Web Locks를 지원하는 브라우저가 필요합니다. 지원하지 않으면 저장을 거절하고 안내합니다. 시야 체크 도중 화면 폭이나 배율이 바뀌면 해당 측정을 기록하지 않고 다시 시작하도록 안내합니다.

<img src="docs/readme/divider.svg" alt="" width="100%" />

## 👥 팀원 및 역할

<table>
<tr>
<td align="center" width="50%" valign="top">
<a href="https://github.com/knu3146"><img src="https://github.com/knu3146.png?size=120" width="96" alt="권나윤" /></a><br />
<b>권나윤</b><br />
<code>ENG</code> · <code>QA</code><br />
<sub>개발 · 품질 검증</sub>
</td>
<td align="center" width="50%" valign="top">
<a href="https://github.com/codepilot386"><img src="https://github.com/codepilot386.png?size=120" width="96" alt="김우진" /></a><br />
<b>김우진</b><br />
<code>CM</code> · <code>PM</code><br />
<sub>형상관리 · 프로젝트 관리</sub>
</td>
</tr>
<tr>
<td valign="top">

- 웹 서비스 개발 전반(화면·로컬 서버·계정 API)
- 영상 보기 모델 학습·데이터 감사, v0.4~v1.0 예비 외부 테스트
- 기기 안 암호화 보관함, 위치 맞춤 시야 검사, 경과관찰 기록·백업
- 개인정보 보호 설계와 로컬 서버·메일 인증 보안 강화
- README 개편, 근거·평가 문서 일부 작성

</td>
<td valign="top">

- MS Project로 일정·작업 계획과 진행 관리
- Teams 기반 산출물·변경 형상관리
- 여러 문서 자료 작성·관리
- 2·3차 수정(두드리기·박자·시야 기기 정보), 시연 전 수정
- README 수치 정정, 원문·코드 대조

</td>
</tr>
</table>

팀원별 담당 기능과 근거 PR·커밋은 [팀원별 개별 기여](TEAM_CONTRIBUTIONS.md)에 나눠 적었습니다.

<br />

<img src="docs/readme/footer.svg" alt="SIRIUS" width="100%" />
