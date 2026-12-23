> **최신 적용 지침 (2026-11-25)**: 이 문서는 구버전 원문을 증거 보존을 위해 그대로 싣고, 최상단에서 최신 내용으로 덮어 해석한 복사본이다. 아래의 2026-11-16/17 서술 중 ‘현행’ ‘Push C2 질량’ ‘Lift 0.3–3 N’ ‘신규 수집 불허’ ‘학습 미완료’ 등은 과거 시점의 기록이다. **최신 승인/결과는 별첨 `REALWORLD_HANDOFF_20261125.md` 및 `REALWORLD_IMPLEMENTATION_SPEC_20261125.md`를 우선 적용한다.** 이번 작업으로 원격 Ubuntu 데스크톱의 실제 source-of-truth 파일은 수정하지 않았으며, 이 문서의 최신 추가 내용은 사용자 제공 Codex 화면 보고에 기반한다.

# 연구·개발 지식 이전 — 2026-11-16

## 2026-11-16 추가: Push null→0 가정 분석(정식 점수 정의 미변경)

**[사용자 요청·가정 분석 완료]** 원본 null210개를 그대로 보존하고 분석 배열에서만0을 부여한 `J_hyp = 원래 J(유효814개), 오류 시0(210개)`의 Sobol을 계산했다. 기존 물리적 Task J가 아니라 실행 오류까지 벌점으로 포함한 별도 지표다. 이번 요청은 원본 결과 수정, 연구 점수/C2 확정, 시뮬레이션 재개 승인이 아니다.

D6/N128/1024행 A/AB/B 대응 검증, S1 Saltelli/ST Jansen, 완전 블록 bootstrap20,000회·seed20261116. ST는 높이.534993821, 질량.394851264, 테이블마찰.388043558, offset.329396879, 강성.157834515, 속도.054367545다. 물성 순위 점추정은 질량>마찰>강성이지만 질량−마찰 차이는.006807706에 불과하며 bootstrap top1 빈도는질량52.54%/마찰47.46%다. **이 가정만으로 Push C2가 질량으로 확정됐다고 기록하지 않는다.** 원래 직접 물리점수의 Push Sobol은 여전히 미완료다.

근거: `analysis/push_null_zero_hypothesis_20261116T050625Z/`의 analyze.py/sobol_results.json/push_inputs_scores.csv/sobol_bootstrap.npz/verification.json/rank_uncertainty.json. 원본91,191개파일 크기·mtime와 사용 파일 해시 불변 확인. 신규 MuJoCo 실행0회, collector중단유지. 아래 본문에서‘null대체금지’는 원자료/정식분석에 적용하며, 이번 명시적 가정 분석과 구분한다.

이 파일은 새 ChatGPT/Codex 대화를 위한 현행 인계다. **최신 사용자 결정 > 당시 승인 연구설계 > 실제 실행 원자료/동결 소스 > 역사 기록/제안**을 구분한다. 실제 구현 여부는 현 파일·원자료로 확인한다. 아래의 관측은 해당 시뮬레이션 분포와 구현의 결과이며 실물 검증 완료를 의미하지 않는다.

## 1. 현재 우선순위와 금지 사항

- **[최신 사용자 확정]** Lift·Push 연구를 우선 진행하고 Insertion은 수집/중단 상태 그대로 보존한다.
- 수집 자동 재개, 신규 작업 배정, Insertion 대기350개 실행, 신규 MuJoCo 시뮬레이션, 오류 행 재실행은 금지다. 과거 실행 승인으로 현재 금지를 우회하지 않는다.
- 원본 collection의 입력/점수/summary/trajectory/행/중단 파일을 변경·삭제·이동·덮어쓰지 않는다. null을0으로 대체하거나 Saltelli 행을 삭제/임의 표본으로 교체하지 않는다.
- 현재 요청에서 수행한 것은 기존 데이터 분석과 Viewer 선정/명령, 문서 정리뿐이다. Viewer를 자동으로 열거나 실물 로봇을 제어하지 않았다.
- 실행 환경은 Ubuntu simulation desktop (`rllab-pc`)이다. 실제 PiPER/CAN/ROS 작업은 다른 노트북이며 이 데스크톱에 하드웨어 스택을 복구/설치하지 않는다.
- 이전 `saltelli_main_20261109T151700Z/episodes/`는 사용자가 삭제했다. 복구/백업을 시도할 대상이 아니다. 남은 이전 설계/분석 기록과 이번 collection을 혼합하지 않는다.

## 2. 연구 목적·전체 구조

POSTECH 종합설계 **Task-aware Selective Probing for Deformable Object Manipulation**. 동일 형상 물체의 θ=(m,k_eff,μ_table)와 Task별 행동u를 입력받아 실제 MuJoCo J를 수집한다. 동일 `(θ,u,J)` 구조화 데이터로 직접 Sobol과 Task 점수 예측 MLP를 준비하며, 별도의 동등 Sobol 예산을 추가하는 구조가 아니다.

직접 Sobol의 물성3개 ST 중 top1만 C2의 측정 대상이다. 행동변수는 점수 민감도 분석에는 포함하지만 측정 대상으로 선택하지 않는다. C0는0개, C1은실제추정3개, C2는Task별1개를 제공한다. 동일 모델/행동 후보/예산으로 미측정 물성에 대해 기대 점수를 주변화하고 행동을 선택한다. oracle 참값 유출을 막는다. MLP 학습·독립 실물 비교·통계적 가설 검증은 이번 분석에서 수행하지 않았다.

## 3. 승인 범위와 실제 구현

공통 **독립 균등** 물성: **m10–200g, k_eff0.3–1.0N/mm, μ_table0.1–1.0**. 물체–그리퍼 마찰은고정.5이며 table μ 변화에 따라 바뀌지 않는다. 시뮬레이션은45mm cube다. 목표 k_eff는 가상 압축 프로토콜로 Young값을 보정해 사용하며, 보정된 실제 k도 별도 기록한다. Sobol 입력은 목표 k좌표를 그대로 사용한다. 실물 형상/재료·μ/N환산은 별도 검증 대상이다.

| Task | 행동1 | 행동2 | 행동3 |
|---|---|---|---|
| Lift | 양면 접촉 정상력 합0.3–3.0N | 파지 높이0.55–1.00H | 상승 가속도0.05–0.20m/s² |
| Push | 속도0.01–0.05m/s | 접촉 높이0.55–0.90H | 측방 Offset−0.15–+0.15W |
| Insertion | 정상력 합3.0–6.0N | 파지 높이0.50–0.90H | 좌우 기울기−15–+15° |

위 값은 `minimal_scene/research_spec.py` 및 동결 설계/실제 config/action에 대응한다. 과거 고정 강성.05–.4 탐색이나 제한 물성에서22/40 J1이라는 결과는 별도 validation 기록이며 정식 전체 분포·이번 결과와 혼합하지 않는다.

## 4. Task별 고정 로직·점수

- 공통 arm zero `[0,0,0,0,0,0]rad`; MuJoCo3.13.0. timestep Lift/Push=.0005s, Insertion=.00025s, 기존 solver/관절 제한/실제 접촉 물리 유지. 6worker/headless/각BLAS·OMP1thread, 중앙 잠금/작업 배정/원자적 결과/보정cache/무손실 trajectory 구조다.
- **Lift:** 기존 접근·힘 파지·상승·높이50mm·4초 유지/평가. `J=R_hold*Q_shape`; 최대 폭 압축 ε에 대해 δ=max(0,ε−.10), `Q_shape=(1+exp(−.08/.03))/(1+exp((δ−.08)/.03))`. 기존의 정상 물리 실패는 관측 후 J=0도 유효하다.
- **Push:** zero에서 finger qpos/ctrl 모두 닫힘, 닫힌 형상 기준 초기 배치, world+X로70mm 명령, 해제 후 연속 비접촉.3초 평가. XY목표오차 e(mm) 점수 `(1+exp(−5/2))/(1+exp((e−5)/2))`; 낙하 시0. 실제 e가0이 아니라면 J가1미만일 수 있으며 임의 성공 임계값을 만들지 않는다.
- **Insertion(보존만):** J1/J4=0명령 고정, J2/J3/J5 위치제어, J6 좌우 기울기 및삽입후0복귀. 접근→파지→상대78mm상승→운반→기울기→정렬→Insert→복귀→해제→평가. 하강은각경로의 기존 nominal signed world-z descent×.6(고정mm거리/네번째행동변수가아님). 슬롯.95W=42.75mm, 평가목표15mm. 파지상실조기중단비활성, Insert의사전EE–슬롯차단비활성. 실제접촉/IK/수치/관절제한검사는유지한다.
- **Insertion점수:** 초기형상으로고정한양끝정점ID의변형후실제좌표로world−z깊이를계산, `d_eff=min(d_left,d_right)`; `clip(d_eff/.015,0,1)*Q_shape`, 기존fully_out 판정시0/해제완료조건유지. 한쪽최대leading깊이로점수를대체하지않는다.

## 5. 현재 collection과 중단 상태

현재 collection: `data_collection/saltelli_main_20261115T052708Z/`.

| Task | 계획 | 종료 | 실행 중 | 대기 | 유효 J | J=1 | J=0 | 부분 점수 | J=null |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Lift | 1024 | 1024 | 0 | 0 | 1024 | 321 | 690 | 13 | 0 |
| Push | 1024 | 1024 | 0 | 0 | 814 | 0 | 0 | 814 | 210 |
| Insertion | 1024 | 674 | 0 | 350 | 590 | 0 | 587 | 3 | 84 |
| 합계 | 3072 | 2722 | 0 | 350 | 2428 | 321 | 1277 | 830 | 294 |

**[실측 종료]** STOP요청2026-11-16 13:28:50KST→실행중episode완료후13:33:59KST `stopped_by_request`. 과거PID996533은현재종료,coordinator/workers잠금비점유,실행worker0,interrupted0. 대기350개는미실행이며 J=null294개와다르다. 현재중단상태에서는monitor가표시하는가상ETA를재개계획으로해석하지않는다. 자동재개금지다.

설계는D6/N128/2차제외/Task당1024(128×8),ID0–1023,기저행별순서A,AB_0…AB_5,B. AB_i는A의i열만B값으로교환한다. seed Lift20261103/Push20261104/Insertion20261105. 기존정규화구조·ID를새범위에매핑한별도설계이며이전결과상속없다. source/config/design fingerprint,3072행교환구조,2722종료행의설계↔config/action↔summary/receipt/CSV점수와보정값일치를검증했다.

## 6. Lift 직접 Sobol 결과

| 변수 | S1 | S1 95% CI | ST | ST 95% CI |
|---|---:|---|---:|---|
| 질량 m | 0.635303 | [0.422385, 0.85298] | 0.877629 | [0.696533, 1.07314] |
| 목표 유효 강성 k_eff | -0.046472 | [-0.110668, 0.00028757] | 0.053894 | [6.97822e-06, 0.124174] |
| 테이블 마찰 μ | -9.08079e-06 | [-2.84255e-05, 0] | 2.52595e-09 | [0, 7.90696e-09] |
| 파지 정상력 합 | 0.215726 | [0.0415991, 0.4025] | 0.465679 | [0.31796, 0.630561] |
| 파지 높이/H | -0.0105175 | [-0.080783, 0.0627433] | 0.107778 | [0.0343546, 0.204561] |
| 상승 가속도 | 0.000967842 | [9.01397e-05, 0.00221559] | 2.07703e-05 | [2.50736e-07, 5.29016e-05] |

**물성 ST 순위: 질량 m > 강성 k_eff > 테이블 μ. Lift C2=질량1개.** 행동ST를C2후보로섞지않는다. 질량은이번bootstrap20,000개중물성top1이100%였으나모집단확률/실물검증을의미하지않는다.

J=0을포함한실제1024점수전부사용했다. S1=Saltelli `mean(Y_B*(Y_AB_i−Y_A))/var([Y_A,Y_B])`, ST=Jansen `mean((Y_A−Y_AB_i)^2)/(2var([Y_A,Y_B]))`. 전체Y평균으로한번중심화,모집단분산ddof0,128개완전블록을복원추출한20,000회bootstrap(seed20261116)의점별95%percentile구간이다. 2차지수는계산하지않았다. 음의S1은유한표본추정오차일수있으며0으로자르지않았다. ST신뢰구간이1을넘을수있고ST합을분산설명비율로해석하지않는다. 실물·다른분포로일반화하지않는다.

## 7. Push null 및 최소 후속 작업

| Push null 유형 | 개수 | 확인된 단계·원인 |
|---|---:|---|
| IK 오류 | 0 | 해당 없음 |
| numerical_invalid | 88 | push 87, release 1; `Observed tetrahedron inversion` |
| robot_environment_contact | 89 | push 단계의 실제 로봇–환경 접촉 안전 조건 |
| release_not_observed | 33 | post_release 32, release 1; 제한 시간 내 연속 비접촉 0.3초 확보 실패 |
| 기타 오류 | 0 | 해당 없음 |

128개블록중영향블록70개,완전유효블록58개. 814개만추려일반Sobol을계산하지않았다.

**[후속 제안·실행 미승인]** Push의 210개 ID/원래 입력을 고정한 채 오류별 해결안을 작성해 사용자 승인을 먼저 받는다. 동일 Task 정의·접촉 물리·수치 설정을 보존하는 실행상의 수정으로 해결할 수 있는 경우에만 별도 후속 버전에서 해당 210개를 재시도하고 원본을 보존한다. 기존 814개와 새 결과의 통합은 source/config 차이와 물리적 동등성 검증을 거친 명시적 채택이 필요하다. 제어 경로·물리·solver·점수/안전 중단 의미를 변경해야 한다면 기존 814개와 섞지 말고 승인 후 새 Push 1024개를 일관된 버전으로 수집해야 한다. 단순 재실행이 결정론적 오류를 해결한다고 가정하지 않는다. 모든 1024개 대응 J가 유효해진 뒤 전체 A/B/AB 블록을 검증해 직접 Sobol을 계산한다. 지금은 수정·재실행·보간·0 대체·행 삭제 모두 하지 않는다.

## 8. Insertion 현황 보존

674개종료/590개유효(J0=587,부분점수3,J1없음)/null84/대기350이다. null은메시반전71,release_not_observed12,운반중early_fixture_contact_transport1. 전체1024개가완료된데이터가아니며Insertion Sobol/C2결정은수행하지않는다. 향후작업을자동재개하지않는다. 부분 점수 3개는 `insertion_0208`, `insertion_0210`, `insertion_0211`이다. 구조화된 인접 행이어서 질량·행동은 같고 강성/마찰만 다르다.

## 9. Viewer 대표 사례·재생

입력 표의 수치는 표시용 반올림이며 정밀값은 `viewer_selection.json`/원래 config에 보존했다. 물성 순서는 **m[g], k[N/mm], μ**다. 행동 순서는 Lift=**F[N], h/H, a[m/s²]**, Push=**v[m/s], h/H, offset/W**, Insertion=**F[N], h/H, θ[°]**다. 실제 episode 경로는 `data_collection/saltelli_main_20261115T052708Z/episodes/<Task>/<ID>`이며 아래 명령에 모두 명시돼 있다.

| Task/유형 | ID | 물성 (m,k,μ) | 행동 3개 | J | 종료 상태 | 오류/물리 실패 기록 |
|---|---|---|---|---:|---|---|
| lift / J=1 | lift_0669 | 24.2851, 0.305738, 0.773697 | 0.784309, 0.582395, 0.196549 | 1 | completed | 없음 |
| lift / J=1 | lift_0358 | 22.5212, 0.863012, 0.173485 | 2.72279, 0.96787, 0.057136 | 1 | completed | 없음 |
| lift / J=1 | lift_0564 | 131.388, 0.943573, 0.852091 | 2.90457, 0.592776, 0.136092 | 1 | completed | 없음 |
| lift / J=0 | lift_0795 | 10.4307, 0.424511, 0.858927 | 0.351605, 0.980669, 0.188217 | 0 | completed_physical_failure | grip_force_target_not_settled |
| lift / J=0 | lift_0662 | 156.665, 0.995277, 0.187052 | 2.42501, 0.616872, 0.0684126 | 0 | completed_physical_failure | bilateral_contact_lost_rise |
| lift / J=0 | lift_0623 | 191.255, 0.384212, 0.916364 | 2.7573, 0.920715, 0.103409 | 0 | completed_physical_failure | bilateral_contact_lost_rise |
| lift / 0<J<1 | lift_0359 | 52.6918, 0.337779, 0.125981 | 1.31527, 0.910923, 0.057136 | 0.976 | completed | 없음 |
| lift / 0<J<1 | lift_0627 | 107.794, 0.731262, 0.722819 | 2.93899, 0.878209, 0.194194 | 0.995875 | completed | 없음 |
| lift / 0<J<1 | lift_0177 | 103.814, 0.978623, 0.404142 | 2.91528, 0.903594, 0.0504242 | 0.926875 | completed | 없음 |
| push / 0<J<1 | push_0413 | 32.7049, 0.380654, 0.995778 | 0.0135905, 0.571718, -0.136263 | 0.234847 | completed | 없음 |
| push / 0<J<1 | push_0405 | 178.786, 0.956848, 0.131761 | 0.0319774, 0.889459, 0.0513044 | 0.964095 | completed | 없음 |
| push / 0<J<1 | push_0457 | 197.687, 0.301663, 0.246208 | 0.0170185, 0.564354, 0.0635789 | 0.87235 | completed | 없음 |
| push / J=null | push_1017 | 13.7448, 0.570689, 0.141439 | 0.0250317, 0.56654, -0.139602 | null | physical_stop | robot_environment_contact / push |
| push / J=null | push_0225 | 159.858, 0.865989, 0.806069 | 0.0464958, 0.854129, 0.133698 | null | physical_stop | release_not_observed / post_release |
| push / J=null | push_0409 | 171.866, 0.380654, 0.995778 | 0.0135905, 0.710904, -0.136263 | null | numerical_invalid | numerical_invalid / push |
| insertion / J=0 | insertion_0262 | 39.3858, 0.332468, 0.892149 | 5.87501, 0.555833, 14.0409 | 0 | completed | 없음 |
| insertion / J=0 | insertion_0265 | 175.369, 0.955649, 0.173477 | 4.02405, 0.7593, -13.0739 | 0 | completed | 없음 |
| insertion / J=0 | insertion_0405 | 173.358, 0.418666, 0.850175 | 3.27511, 0.898785, 13.813 | 0 | completed | 없음 |
| insertion / 0<J<1 | insertion_0211 | 180.891, 0.47244, 0.929437 | 5.72141, 0.502067, -12.5483 | 0.966332 | completed | 없음 |
| insertion / 0<J<1 | insertion_0210 | 180.891, 0.526635, 0.60313 | 5.72141, 0.502067, -12.5483 | 0.463194 | completed | 없음 |
| insertion / 0<J<1 | insertion_0208 | 180.891, 0.47244, 0.60313 | 5.72141, 0.502067, -12.5483 | 0.963304 | completed | 없음 |
| insertion / J=null | insertion_0471 | 197.267, 0.973238, 0.17648 | 3.28036, 0.599791, -14.8875 | null | physical_stop | release_not_observed / release |
| insertion / J=null | insertion_0261 | 39.3858, 0.332468, 0.892149 | 5.87501, 0.629809, 9.30306 | null | numerical_invalid | numerical_invalid / insert |
| insertion / J=null | insertion_0298 | 176.768, 0.573884, 0.831039 | 5.16768, 0.894671, -9.21688 | null | physical_stop | early_fixture_contact_transport / transport |

총24개선정,모두완료표시/scene·summary·trajectory해시/ZIP CRC/필수배열크기·유한값/mesh파일존재를검사했다. Liftnull,PushJ1/J0,InsertionJ1은해당없음이다. 실제GUI재생은사용자가수행하며이번에는자동으로창을열지않았다. 재생은저장상태복원이며새물리적분을하지않는다. 중단실험은마지막저장프레임까지만재생한다. 창닫으면다음실험으로넘어가며CPU/RAM을추가사용한다.

```bash
#!/usr/bin/env bash
cd /home/rllab/selective_probing_minimal_sim
PY=/home/rllab/selective_probing_sim/.venv/bin/python
EP=data_collection/saltelli_main_20261115T052708Z/episodes

# lift: one; total available 321
"$PY" -B minimal_scene/replay_episode.py "$EP/lift/lift_0669" "$EP/lift/lift_0358" "$EP/lift/lift_0564"

# lift: zero; total available 690
"$PY" -B minimal_scene/replay_episode.py "$EP/lift/lift_0795" "$EP/lift/lift_0662" "$EP/lift/lift_0623"

# lift: partial; total available 13
"$PY" -B minimal_scene/replay_episode.py "$EP/lift/lift_0359" "$EP/lift/lift_0627" "$EP/lift/lift_0177"

# lift: null; total available 0
# 해당 없음

# push: one; total available 0
# 해당 없음

# push: zero; total available 0
# 해당 없음

# push: partial; total available 814
"$PY" -B minimal_scene/replay_episode.py "$EP/push/push_0413" "$EP/push/push_0405" "$EP/push/push_0457"

# push: null; total available 210
"$PY" -B minimal_scene/replay_episode.py "$EP/push/push_1017" "$EP/push/push_0225" "$EP/push/push_0409"

# insertion: one; total available 0
# 해당 없음

# insertion: zero; total available 587
"$PY" -B minimal_scene/replay_episode.py "$EP/insertion/insertion_0262" "$EP/insertion/insertion_0265" "$EP/insertion/insertion_0405"

# insertion: partial; total available 3
"$PY" -B minimal_scene/replay_episode.py "$EP/insertion/insertion_0211" "$EP/insertion/insertion_0210" "$EP/insertion/insertion_0208"

# insertion: null; total available 84
"$PY" -B minimal_scene/replay_episode.py "$EP/insertion/insertion_0471" "$EP/insertion/insertion_0261" "$EP/insertion/insertion_0298"

```

현재상태/입력/결과조회(읽기전용):

```bash
cd /home/rllab/selective_probing_minimal_sim
PY=/home/rllab/selective_probing_sim/.venv/bin/python
COL=data_collection/saltelli_main_20261115T052708Z
"$PY" -B minimal_scene/collection_monitor.py --collection "$COL" status
"$PY" -B minimal_scene/collection_monitor.py --collection "$COL" list --task push --state failed --limit 20
"$PY" -B minimal_scene/collection_monitor.py --collection "$COL" show push_1017
```

## 10. Real-world Lift·Push 검증 준비

| 구분 | 다음 준비 작업 | 현재 경계 |
|---|---|---|
| D435i 초기 정렬 | 카메라–로봇–테이블 좌표변환, 테이블 평면, 물체 W/H·초기 위치와 방향, 영상/관절 타임스탬프 및 가림 오차 확인 | simulator truth를 실물 센서 검증 결과로 취급하지 않음 |
| 실제 물성 Probing | 관절 effort 기반 질량 추정·분해능, 힘–변위 유효 강성, 실제 표면의 테이블 마찰 추정 절차·오차 확인 | 하드웨어 노트북에서 별도 승인 후 수행. 압축 후 복원 관찰을 probing으로 다시 추가하지 않음 |
| MuJoCo→PiPER 행동 대응 | zero/닫힌 Push 준비, +X 축, 속도·높이/H·측방/W·상승 가속도·70mm 거리 대응, 실제 양면 정상력 합의 N 환산·분해능/포화 측정 | effort/actuator 출력을 보정된 파지력으로 간주하지 않음. 시뮬레이션 그리퍼μ=.5가 실물에서 실증된 것은 아님 |
| 실제 Task J | Lift 바닥50mm·4초 유지 비율과 최대 폭 압축, Push 70mm 목표의 XY 위치오차와 실제 해제 후 연속 비접촉0.3초 측정 | 기존 점수식 유지; 힘·형상·위치 측정 오차/가림/재접촉 판정을 SOP로 확정해야 함 |
| C0/C1/C2 | 동일 Task MLP/행동 후보/탐색 예산/평가기준; 미측정 물성은 승인 prior로 주변화하고 동일 물체에서 조건 비교 | C0 추정0개, C1 실제추정3개(oracle 아님), Lift C2 질량1개. Push C2는 완전한 직접 Sobol 이후 결정; 참값은 평가 로그에만 둠 |
| Probing 시간 | 최초 물체 접촉→추정값 사용 가능 시점의 실제 wall-clock 기록, 실패/재시도·C1 공유 동작/합산 규칙 명시 | 모든 probing을 해 놓고 정보만 숨겨 비용 절감을 주장하지 않음. 반복수·시간초과·통계적 비열등성 기준은 별도 확정 필요 |

**후속 우선순위(제안)**: Lift의동일데이터로MLP학습/검증분할·행동선택기를정하고(Saltelli관련행의데이터누출주의),물성질량만제공하는C2와C0/C1평가프로토콜을준비한다. 병행해Pushnull해결안을승인받을수있는구체안으로만든다. 실물은카메라좌표/힘단위대응과probing정확도부터독립적으로확인하고Lift·Push동일점수관측·시간기록프로토콜을확정한다. Insertion은현상태보존이다. 모델구조/정규화/분할·실물반복수·통계기준을확정됐다고기록하지않는다.

## 11. 재현 자료·읽기 순서

분석루트: `analysis/main_review_20261116T044748Z/`.

- `review_collection.py`: 원본읽기전용분석코드,MuJoCoimport/실행없음.
- `lift_sobol.json`, `lift_sobol.csv`, `lift_inputs_scores.csv`, `lift_bootstrap.npz`: 지수/입력·점수/seed·복원추출블록보존.
- `source_samples.jsonl`, `source_lift_design.npz`, `source_*manifest.json`, `consumed_input_sha256.json`: 사용한설계·출처해시.
- `push_null_classification.json`, `push_missing_block_structure.json`: 210개ID/유형/단계/블록누락목록.
- `viewer_selection.json`, `viewer_commands.sh`: 정밀입력/실제경로·재생검증/명령.
- `stopped_collection_status.json`, `analysis_verification.json`: 중단상태·보존·대응검증. 원본 collection 91,191개 파일의 크기/mtime 불변을 확인했다.
- `documentation_before.json`: 이번정리전기존MD전문보존. `initial_analysis_attempt/`는점수계산후Viewer선정계산을중단한첫분석산출물보존본이며최종결과는상위파일이다. 새로운MuJoCo실행과무관하다.

읽기순서: `AGENTS.md` → 이파일 → `docs/RESEARCH_DECISIONS.md` → `docs/SIMULATION_TECHNICAL_STATUS.md` → 필요시 `docs/RESEARCH_PLAN_AUDIT_STAGE_A_2026-10-27.md`와원문. 10월감사는당시시점기록이며현재정식범위/완료상태로읽지않는다. `docs/CHAT_HANDOFF_LATEST.md`는이파일의포인터를최우선으로읽는다.

## 12. 새 대화 시작 프롬프트

> `/home/rllab/selective_probing_minimal_sim`에서 AGENTS.md, docs/CHAT_HANDOFF_20261116.md, docs/RESEARCH_DECISIONS.md, docs/SIMULATION_TECHNICAL_STATUS.md를순서대로읽고현상태를확인하라. Lift·Push연구를우선하고Insertion은대기350개를포함해그대로보존한다. collection은saltelli_main_20261115T052708Z이며중단완료상태다. 자동재개·신규MuJoCo실행·Pushnull재실행·데이터삭제/수정은하지않는다. Lift직접Sobol은1024개전부사용했고물성ST1위질량을C2로선택했다. Push는814유효/210null이므로불완전행을제외한일반Sobol계산금지다. 승인연구설계/실제코드/완료분석/미해결/제안작업을구분하고내다음지시를기다려라.
