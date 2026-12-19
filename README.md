# gf2m-circuits-fixed

**표준 다항식 기저(Standard Polynomial Basis, `{1, x, ..., x^{m-1}}`) + 2-입력 `{AND, XOR}` 모델**에서의 유한체 곱셈기 회로 2종(`GF(2^12) mod 0x1009` 207게이트·깊이 7, `GF(2^7) mod 0x89` 81게이트·깊이 6) 및 독립 검증·PR 제출 패키지입니다.

두 회로 모두 **국소 탐색·휴리스틱 선형층 합성 결과(상한 개선)이며 전역 최소 증명이 아닙니다.** (타워/복합체 기저나 `XNOR`/`MUX` 포함 게이트 모델은 비교 범위 밖입니다.)

## 디렉터리 구조

- `pr_contrib/` — `Swapnil-jain/gf2m-circuits`의 `multipliers/contrib/` 규격에 맞춘 PR 드롭인 파일 (`circuits/`, `commitment/`, `lean/`, `sources/`, `tools/` 미수정)
  - `circuits/f12_d7.slp`: GF(2^12) mod `x^12+x^3+1` (`0x1009`), **207 = 81 AND + 126 XOR, 깊이 7** (출력별 `[7, 6, 6, 7, 6, 6, 7, 6, 6, 7, 7, 7]`, AND 깊이 1)
  - `circuits/f73_d6.slp`: GF(2^7) mod `x^7+x^3+1` (`0x89`), **81 = 32 AND + 49 XOR, 깊이 6** (출력별 `[6, 5, 6, 6, 6, 6, 6]`, AND 깊이 1)
  - `verify/f12_d7.txt`, `verify/f73_d6.txt`: 업스트림 `multipliers/tools/verify.py --controls 12` 실제 실행 결과
  - `SHA256SUMS.new`: 신규 회로 2개 해시, `SHA256SUMS`: 기존 업스트림 5개 + 신규 2개 통합본
  - `README.md`: 기존 `multipliers/contrib/README.md`에 신규 행·출처·파레토 비교·검증 명령 반영본
  - `PR_DESCRIPTION.md`: GitHub PR 제목 및 본문 초안 (Apache-2.0, 출처·트레이드오프·파레토·하한 범위 명시)
- `nist_slp/` — NIST `usnistgov/Circuits` 엄격 준수(말미 마침표 `.` 제거) SLP 파일 및 강화된 독립 검증기
  - `gf4096-12-3-0-mult-207g-d7.slp`, `gf128-730-mult-81g-d6.slp`
  - `verify_mceliece_gf12.py`, `verify_slp.py` (Python 3 표준 라이브러리 전용, LF + 말미 개행 통일, 각각의 Kraft 깊이 하한 자동 증명 포함)
  - `SHA256SUMS`: `nist_slp/` 내 4개 파일 해시
- `SHA256SUMS`: 전체 산출물 통합 해시

## 핵심 개선 및 투명한 출처·파레토 정리

1. **GF(2^12) mod `x^12+x^3+1` (`0x1009`, Classic McEliece `mceliece348864`) — `207 = 81 AND + 126 XOR, depth 7`**
   - **출처(Provenance):** Find–Peralta (2019)의 비환원 다항식 곱셈기 `s_12_m_6.opt.rem`($M(12)=207$)의 81-AND 곱 집합(`30` pre-XOR + `81` AND)에 `0x1009` 환원을 병합하고 후단 선형층을 `96` XOR·최대 깊이 **7**로 합성하여, 비환원 $M(12)=207$ 대비 환원 오버헤드 `+0` 및 Jain의 layered floor(`207`)에 도달했습니다.
   - **비교 및 트레이드오프:** Swapnil Jain (2026.10) `final_f12.slp` (`210 = 78 AND + 132 XOR, depth 17`) 대비 **총 게이트 `-3`, 깊이 `-10`**을 줄였으나, **AND 게이트는 `+3` 증가(81 vs 78)하고 XOR이 `-6` 감소(126 vs 132)**한 트레이드오프가 있습니다.
   - **깊이 6 불가능 하한(이 81-AND 분해 한정):** 81개 AND 이중선형 형식이 $\mathbb{F}_2$ 위에서 선형독립(랭크 `81/81`)이고 모든 AND가 이론적 최소 깊이에 도달하며, 출력 `C11`의 깊이 6 기준 Kraft 합이 `9/32 + 12/16 + 3/8 = 45/32 = 1.40625 > 1`(`C0`, `C10`도 `9/8 = 1.125 > 1`)이므로 **이 고정된 81-AND 분해 + 2-입력 XOR 후단 모델에서는 깊이 6이 불가능**합니다.

2. **GF(2^7) mod `x^7+x^3+1` (`0x89`) — `81 = 32 AND + 49 XOR, depth 6`**
   - **출처(Provenance):** Swapnil Jain (2026.10) `final_f73_d6.slp`와 18/32개 곱만 공유하는 **독자적 32-AND 이중선형 분해(역방향 `3+4` 분할)**를 사용하여 비환원 $M(7)=81$ 대비 환원 오버헤드 `+0` 및 Jain의 layered floor(`81`)에 도달했습니다.
   - **파레토(Pareto) 비교:**
     - vs Jain `final_f73_d6.slp` (`83 = 32 AND + 51 XOR, depth 6`): 동일 32 AND·동일 최대 깊이 6에서 **XOR `-2` (`-2` 총 게이트)**.
     - vs CMT (2010) `slp_730.txt` / NIST `gf128-730-mult.slp` (`85 = 40 AND + 45 XOR, depth 5`): **총 게이트 `-4` (`-8` AND)**이되 깊이는 `+1`(6 vs 5)이므로, 게이트-깊이 파레토 전선에서 **`(85g, depth 5)`와 `(81g, depth 6)`이 모두 파레토 최적**입니다.
   - **깊이 5 불가능 하한(이 32-AND 분해 한정):** 32개 AND 형식이 선형독립(랭크 `32/32`)이고 모든 AND가 최소 깊이에 도달하며, `C5`의 깊이 5 기준 Kraft 합이 `3/16 + 4/8 + 2/4 = 19/16 = 1.1875 > 1`이므로 **이 고정된 32-AND 분해 + 2-입력 XOR 후단 모델에서는 깊이 5가 불가능**합니다(`0x89`의 다른 분해에서의 깊이 5는 CMT `85g, d5`처럼 가능).

## SHA-256 요약

### `pr_contrib/circuits/`
- `9d92d434860bccd84d96620bd0acc2590e7a93141f2d908d623b46fe70113d7c  f12_d7.slp`
- `470d368151c4fb7d5e39684ca467d512ecf0dc47be04ecd2c8c5410eba39d617  f73_d6.slp`

### `nist_slp/`
- `6e41c8f267301c36492308c06b720f93dab49a4e3a7977034808f39179d57cac  gf4096-12-3-0-mult-207g-d7.slp`
- `a626056f2d984864ccdbaf533b9824acf51ab70522ea039de70464507273268a  gf128-730-mult-81g-d6.slp`
- `8e3d37f74c15b2b9203c8fa80a5219aea106c2a5dfc0508f413653a4caad830b  verify_mceliece_gf12.py`
- `cc547e06a72b360dc891ec2f0defcab397d465a2c07a7e8ee01cc51b3bfab5d5  verify_slp.py`

## 검증 방법

```sh
# 1) NIST 엄격 SLP 단독 검증 (인자 없이 기본 파일 실행)
cd nist_slp
python3 verify_mceliece_gf12.py
python3 verify_slp.py
shasum -a 256 -c SHA256SUMS

# 2) Swapnil-jain/gf2m-circuits PR 반영 절차 (multipliers/ 기준)
cp pr_contrib/circuits/f12_d7.slp pr_contrib/circuits/f73_d6.slp <repo>/multipliers/contrib/circuits/
cp pr_contrib/verify/f12_d7.txt pr_contrib/verify/f73_d6.txt <repo>/multipliers/contrib/verify/
cp pr_contrib/SHA256SUMS <repo>/multipliers/contrib/SHA256SUMS
cp pr_contrib/README.md <repo>/multipliers/contrib/README.md
cd <repo>/multipliers
python3 -I tools/verify.py contrib/circuits/f12_d7.slp --field 0x1009 --controls 12
python3 -I tools/verify.py contrib/circuits/f73_d6.slp --field 0x89 --controls 12
cd contrib/circuits && shasum -a 256 -c ../SHA256SUMS
```

PR 본문은 `pr_contrib/PR_DESCRIPTION.md`를 그대로 사용하실 수 있습니다. (원본 저장소의 `circuits/`, `commitment/`, `lean/`, `sources/`, `tools/`는 변경하지 마세요.)
