# 최종 발표용 Viewer 사례 및 PCA 시각화
작성일: 2026-12-21. 원본 실험·모델·점수·행동 선택 로직은 변경하지 않았다.
## 1. 완료 범위와 실제로 없는 사례
선형 PCA PNG3개와 RBF Kernel PCA PNG3개를 각각300 DPI로 생성했다. 낮은 유효 J 사례4개와 null 사례3개를 선정했다. **최종 Lift에는 physical_stop null이 없으므로 요청8개 중1개는 미존재이며, 실제 재생 명령은7개다.** 유효0점의 물리적 실패 또는 수치 무효에 앞선 물리적 실패를 물리적 중단 null로 재분류하지 않았다. 과거 파일럿·구버전 데이터는 사례와 PCA에 사용하지 않았다.
Lift 수치 무효1개만 누락된 재생 궤적을 복원하기 위해 사용자 승인 범위에서 별도 재실행했다. 나머지6개는 기존 궤적 재생이다. 재실행을1024개 데이터에 추가하거나 기존 행을 교체하지 않았다.
## 2. 데이터셋과 실제 설정
| Task | 최종 데이터 절대 경로 | 완료/PCA 입력 | 유효 J/null | 버전 |
|---|---|---:|---:|---|
| Lift | `/home/rllab/selective_probing_minimal_sim/analysis/lift_push_final_20261122T112342Z/lift_main` | 1024 | 1010/14 | F0.3–6N, 압축 margin0; seed2026112203 |
| Push | `/home/rllab/selective_probing_minimal_sim/data_collection/push_saltelli_compensation8_20261208` | 1024 | 772/252 | 수평 EE,70mm 전진에 고정+8mm; v0.05–2m/s; seed2026112204 |
| Insertion | `/home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217` | 1024 | 896/128 | 슬롯0.98W; seed20261105 |

PCA 입력은 각Task의 물성3개와 행동3개다. 질량kg, 목표유효강성N/mm, 테이블 마찰은 공통이다. Lift 행동은 양측 정상력합N·파지높이/H·상승가속도m/s², Push는 명령속도m/s·접촉높이/H·측방offset/W, Insertion은 양측 정상력합N·파지높이/H·J6기울기deg다. 초기조건/solver/접촉/점수는 각 collection의 동결 코드와 저장 config를 따른다. 물성의 목표 강성과 보정 결과는 구분한다.
## 3. 낮은 J 사례4개

### low_push_A: push_0617
- Task: push; 원본 상태: `completed`. 원본 유효 점수이며 null→0 표본이 아니다.
- 물성: m=186.260948g (0.186260947697kg), k=0.750593773N/mm, μ=0.100722780.
- 행동: `{"speed_m_s": 1.7225942238233984, "height_ratio": 0.8369643596466632, "lateral_offset_ratio": 0.04874992920085788}`. 단위는 위 입력 정의를 따른다.
- J=3.42365418834e-40; 구성요소: `{"Q_pos": 3.4236541883414815e-40, "fall_multiplier": 1}`. 평가시각 10.993500s.
- 선정 이유/확인된 원인: 해제 후 추가 X 이동 220.871mm를 포함해 총 X 이동 255.985mm로 목표70mm를 크게 초과했다. 최종 XY 오차186.903mm가 위치 점수를 거의0으로 만든다. fallen=False이므로 낙하0점이 아니다. 고속·낮은 마찰이라는 입력은 확인되지만 단일 물성의 인과효과는 확정하지 않는다.
- 원본: `/home/rllab/selective_probing_minimal_sim/data_collection/push_saltelli_compensation8_20261208/episodes/push/push_0617`.

```bash
/home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/presentation_viewer.py /home/rllab/selective_probing_minimal_sim/data_collection/push_saltelli_compensation8_20261208/episodes/push/push_0617
```

### low_push_B: push_0971
- Task: push; 원본 상태: `completed`. 원본 유효 점수이며 null→0 표본이 아니다.
- 물성: m=88.225228g (0.0882252281811kg), k=0.852912074N/mm, μ=0.937593219.
- 행동: `{"speed_m_s": 0.07490380262024701, "height_ratio": 0.8517996881622821, "lateral_offset_ratio": 0.008012392837554227}`. 단위는 위 입력 정의를 따른다.
- J=0.024666267228; 구성요소: `{"Q_pos": 0.02466626722797532, "fall_multiplier": 1}`. 평가시각 12.135500s.
- 선정 이유/확인된 원인: 총 X 이동57.603mm로 목표70mm에 못 미치고 최종 XY 오차12.516mm가 남았다. 낙하 없이 위치 점수0.024666이 계산된다. A의 과도한 이동과 달리 목표 미달을 보여주는 저속 사례다. 마찰만을 원인으로 단정하지 않는다.
- 원본: `/home/rllab/selective_probing_minimal_sim/data_collection/push_saltelli_compensation8_20261208/episodes/push/push_0971`.

```bash
/home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/presentation_viewer.py /home/rllab/selective_probing_minimal_sim/data_collection/push_saltelli_compensation8_20261208/episodes/push/push_0971
```

### low_insertion_A: insertion_0016
- Task: insertion; 원본 상태: `completed`. 원본 유효 점수이며 null→0 표본이 아니다.
- 물성: m=162.144360g (0.162144360188kg), k=0.339563258N/mm, μ=0.513133050.
- 행동: `{"grip_force_N": 3.6419244976714253, "height_ratio": 0.8923854231834412, "tilt_deg": 11.250763172283769}`. 단위는 위 입력 정의를 따른다.
- J=0; 구성요소: `{"Q_depth": 1.0, "Q_shape": 1.0, "fully_out_multiplier": 0}`. 평가시각 33.006500s.
- 선정 이유/확인된 원인: force_settled=False이고, 상승 단계 말 두 패드 접촉이 모두0이다. 물체 중심 Z는 파지 후269.086mm에서 상승 후268.684mm로 올라가지 않았다. 이후에도 슬롯 중심 X보다39.818mm 뒤에 남고 슬롯 내부 정점0개, fully_out=True다. 깊이항1·형상항1이어도 슬롯 밖 판정의 승수0으로 실제 J=0이다. 파지/운반 실패를 시각적으로 확인할 수 있다.
- 원본: `/home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0016`.

```bash
/home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/presentation_viewer.py /home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0016
```

### low_insertion_B: insertion_0988
- Task: insertion; 원본 상태: `completed`. 원본 유효 점수이며 null→0 표본이 아니다.
- 물성: m=78.314988g (0.0783149877097kg), k=0.916637109N/mm, μ=0.144065026.
- 행동: `{"grip_force_N": 5.886822617612779, "height_ratio": 0.5058746442198754, "tilt_deg": -13.868024088442326}`. 단위는 위 입력 정의를 따른다.
- J=0.302397917896; 구성요소: `{"Q_depth": 0.30239791789647974, "Q_shape": 1.0, "fully_out_multiplier": 1}`. 평가시각 34.503500s.
- 선정 이유/확인된 원인: 물체를 상승·운반한 기록과 최종 슬롯 내부 정점19개가 있다. 최종 양끝 깊이4.536mm/8.774mm 중 작은 값을15mm로 나누어 Q_depth=0.302398이다. fully_out=False,Q_shape=1이므로 낮은 점수는 형상 페널티가 아니라 얕고 비대칭인 삽입 깊이에서 나온다.
- 원본: `/home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0988`.

```bash
/home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/presentation_viewer.py /home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0988
```

Push 최솟값 표본은3.423654e−40으로 수학적으로 양수다. 정확한0점은 없다. 사례B는 별도의 목표미달 양상을 설명할 수 있는 J0.024666을 택했다. Insertion 사례B는 양수 표본 중 최저 J0.302398이다. 이는 성공 여부의 새 임계값이 아니다.
## 4. 수치 무효·물리적 중단
**Lift 물리적 중단 null: 없음.** 최종 null14건은 모두 메시 반전의 numerical_invalid다. 그중 일부에 앞선 grip_force_target_not_settled/height_tracking_travel_limit/bilateral_contact_lost_rise 원인이 남더라도 최종 null 분류는 수치 무효다. 빈 유형을 만들거나 구형 실험에서 가져오지 않았다.

### null_lift_numerical: lift_0002
- 물성: m=96.046984g, k=0.445391177N/mm, μ=0.722714432.
- 행동: `{"grip_force_N": 5.570611427910626, "height_ratio": 0.8548210495617241, "acceleration_m_s2": 0.17595706563442948}`. seed=2026112203.
- 원본 분류: `numerical_invalid`, J=null. 최종 점수항은 미평가이며0으로 표시하지 않는다.
- 종료 단계/시각: `hold`, 15.970000s.
- 원인: 원본은 hold 15.970초에 Observed tetrahedron inversion으로 수치 무효. 복원 재실행도 동일 시각·단계·오류·null을 재현했고 최소 사면체 부피비−0.0780777이다. 이 값은 정상 변형 측정으로 해석하지 않는다.
- Viewer는 종료 약4초 전인 11.970s부터 시작한다.

```bash
/home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/presentation_viewer.py /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/reruns/lift_0002 --start-time 11.97
```

### null_insertion_numerical: insertion_0010
- 물성: m=123.238540g, k=0.449263628N/mm, μ=0.878882824.
- 행동: `{"grip_force_N": 5.988556212745607, "height_ratio": 0.7422490317374468, "tilt_deg": 6.38769063167274}`. seed=20261105.
- 원본 분류: `numerical_invalid`, J=null. 최종 점수항은 미평가이며0으로 표시하지 않는다.
- 종료 단계/시각: `insert`, 26.140000s.
- 원인: insert 26.140초에 Observed tetrahedron inversion. 최소 관측 사면체 부피비−0.113150으로 원본 수치 무효 기록과 일치한다. J와 최종 점수항은 평가하지 못했다.
- Viewer는 종료 약4초 전인 22.140s부터 시작한다.

```bash
/home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/presentation_viewer.py /home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0010 --start-time 22.14
```

### null_insertion_physical: insertion_0298
- 물성: m=176.768385g, k=0.573883804N/mm, μ=0.831038918.
- 행동: `{"grip_force_N": 5.167679663747549, "height_ratio": 0.8946711089462043, "tilt_deg": -9.216876095160842}`. seed=20261105.
- 원본 분류: `physical_stop`, J=null. 최종 점수항은 미평가이며0으로 표시하지 않는다.
- 종료 단계/시각: `transport`, 22.345000s.
- 원인: transport 22.345초에 early_fixture_contact_transport로 physical_stop. 물체–fixture 왼쪽 벽 접촉2개가 기록되고 robot_fixture_contacts=0이다. 로봇–환경 충돌이라고 바꾸지 않는다. 의도한 insert 전의 물체–fixture 조기 접촉 중단이다.
- Viewer는 종료 약4초 전인 18.345s부터 시작한다.

```bash
/home/rllab/selective_probing_sim/.venv/bin/python -B /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/presentation_viewer.py /home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0298 --start-time 18.345
```

### Lift 재실행의 버전·보존
원본 입력 `/home/rllab/selective_probing_minimal_sim/analysis/lift_push_final_20261122T112342Z/lift_main/inputs/lift_0002.json`과 저장 calibration을 그대로 사용했고, 원본 collection/source_frozen의 research_tasks.py 및 의존파일 해시를 확인했다. MuJoCo3.13.0/NumPy2.5.3, 원래0.5ms timestep과 단일 BLAS 스레드를 유지했다. 물리 실행은 임의 난수를 쓰지 않으며 설계 seed2026112203과 행ID를 그대로 추적했다.
원본과 복원본의 설정JSON, status=numerical_invalid, error=Observed tetrahedron inversion, J=null, 종료시각15.970000000008026s 및 hold 단계가 일치했다. 복원본은 `/home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/reruns/lift_0002`에만 저장했다. 원본 데이터·수집 상태·학습 데이터는 변경하지 않았다. 재실행 CLI의 종료코드1은 해당 수치 무효의 예상 기록이며 수집 시스템 실패를 감춘 것이 아니다.
## 5. 발표용 Viewer
`/home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/presentation_viewer.py`는 기존 minimal_scene/replay_episode.py를 재사용한 별도 표시 어댑터다. 원래 scene.xml의 상세 PiPER 시각 형상, passive Viewer, 카메라, 저장 qpos/qvel/flex 복원, native 렌더링과 .005초 루프를 유지한다. 로봇을 단순 충돌형상으로 치환하지 않았다. 접촉점·힘벡터는 끄고 화면에는 Task/시간/J/직접점수항만 표시한다. 물성·행동·진단값은 MD에 보존한다.
null은 `null (invalid)` 또는 `null (physical abort)`이며 미평가 구성항은N/A다. 작은 양수는 과학표기로 표시해0으로 보이지 않게 했다. Space=일시정지, R=처음부터, 좌우화살표=프레임이동. 창을 닫으면 종료한다. start-time을 제거하면 전체동작을 재생한다. 전체를차례로보려면 아래를 실행한다.
```bash
bash /home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/support/replay_all_cases.sh
```
## 6. 선형 PCA 방법과 결과
기존 visualize_scores.py의 pca_projection 함수를 그대로 재사용했다. 승인범위 min-max로[0,1] 정규화 후 표본평균을 제거하고 SVD를 적용했다. 단위분산 표준화는 하지 않았다. 가장 큰 절대 loading이 양수가 되도록 부호를 정했다. 완료된 null128/252/14개도 입력이 유효하므로 PCA에 포함했다. J는 입력에 포함하지 않고 색상에만 사용했다. 원본null은 회색×, 유효 J는Viridis0–1이며 파생null0을 사용하지 않았다.
| Task | PC1 (%) | PC2 (%) | 합계 (%) |
|---|---:|---:|---:|
| Lift | 17.38444 | 16.99017 | 34.37462 |
| Push | 17.03173 | 16.87889 | 33.91062 |
| Insertion | 17.29901 | 16.81729 | 34.11630 |

세 Task 모두 PC1+PC2가 약34%의 입력 분산을 보존한다. 원래6차원 정보의 상당부분이 투영에서 사라지므로2D에서 색상이 겹친다고 원공간의 관계가 없다고 결론내리지 않는다. 점수의 인과효과·민감도순위·Task성공영역을 PCA만으로 증명하지 않는다. Insertion은 실제 양수28개/유효896개라는 희소분포를 그대로 표시했다.
## 7. RBF Kernel PCA 방법과 결과
기존 offline_audit.py의 RBF1×median-heuristic 방식을 재현했다. 각Task의 같은 정규화6입력에 대해 전체쌍의 제곱유클리드거리 중앙값을 구하고 gamma=1/median을 적용했다. exp(−gamma·distance²)커널을 이중중심화하고 상위2고유벡터에 고유값 제곱근을 곱했다. Task별1회 계산한 동일2차원좌표를6개패널에 공유한다. 각변수의원래단위값을Cividis로칠하고 독립colorbar와같은좌표범위를사용했다.
| Task | 거리² 중앙값 | gamma |
|---|---:|---:|
| Lift | 0.947882996349 | 1.054982528278 |
| Push | 0.948156506837 | 1.054678202163 |
| Insertion | 0.950504110574 | 1.052073303919 |

이 그림은 입력공간의 비선형 배치와 어떤 입력변수의 변화가 각 방향에 반영되는지 보여준다. 색상은J가아닌각입력변수다. 같은Task6패널에서점위치는동일하며점수의우수성·MLP성능개선·행동선택개선을뜻하지않는다. Kernel 고유값비율은원래입력의선형설명분산과다르므로축에선형PCA비율을표기하지않았다. 분석결과를모델학습·C0/C1/C2선택기에연결하지않았다.
## 8. 생성 파일 절대 경로
- `/home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/lift_linear_pca.png` (300 DPI).
- `/home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/lift_rbf_kernel_pca.png` (300 DPI).
- `/home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/push_linear_pca.png` (300 DPI).
- `/home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/push_rbf_kernel_pca.png` (300 DPI).
- `/home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/insertion_linear_pca.png` (300 DPI).
- `/home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/insertion_rbf_kernel_pca.png` (300 DPI).

보고서: `/home/rllab/selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/FINAL_VISUALIZATION_REPORT.md`. 재현코드·좌표NPZ·상세설정·입력해시·사례JSON·재생기·최소복원실험은 support/에있다. 최상위에는요청한6개PNG와보고서만배치했다.
## 9. 검증
1024개고유ID/Task,1024완료행/Task,설계와원본ledger J대응,승인범위,원본파일SHA256불변을확인했다. PNG해상도/DPI와사례별qpos에서복원한flex좌표를검사하고표시기재생을확인했다. 자세한수치는 support/verification.json과 viewer_smoke.log를따른다. 신규물리실행은누락된Lift수치무효복원1회뿐이며,MLP학습/추론·Sobol재계산·선택기최적화·원본수집재개는없었다.

최종 확인: 선택7개 모두 Viewer 비구동 재생 smoke 확인, 표본별5개 프레임의 flex좌표 복원 오차0m. 표시 업데이트 루프는61.52–62.55updates/s였다. 이는 native 렌더링 FPS의 별도 계측값은 아니므로 FPS 개선 수치로 주장하지 않는다. 원본 입력/소스 해시3254개 및 최종3개 모델 체크포인트 해시가 보존됐다. PNG6개는 각각300DPI이며 선형2400×1800,Kernel3150×1920픽셀이다.
