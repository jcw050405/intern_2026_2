# 고정 8 mm Push Saltelli 수집 및 MLP 학습

Push만 1,024회 수집했다. 동일한 Saltelli 표본의 범위는 명령 속도 0.05–2.00 m/s, 접촉 높이 0.55–0.90 H, offset ±0.15 W였다. 모든 회차의 70 mm 목표 이동에 대해 수평 EE 자세와 최종 높이 증가 8 mm를 적용했다.

유효 J 772회, 원본 null 252회. 원본 null은 보존했고 승인된 실패를 학습용 배열에서만 0으로 변환했다. 원인별 집계 {'tetrahedron_inversion': 175, 'robot_environment_contact': 77}.

기존 Push M0 구조와 블록 단위 분할을 재사용했다. 개발 816행에서 두 학습률을 3-fold로 비교하고 보류 208행에서 평가했다. 마지막 체크포인트는 전체 1,024행으로 재학습했다.

보류 R² 0.21555, MAE 0.13084, RMSE 0.21345.
신규 데이터의 직접 Sobol 물성 ST 1위는 `mu_table`이다. 1·2위의 ST 차이 95% 구간은 [0.17700059338008137, 0.8147452618524098].

| 조건 | 명령 속도 [m/s] | 접촉 높이 [H] | 측방 offset [W] | 예측 기대 J |
|---|---:|---:|---:|---:|
| C0 | 0.05000 | 0.67729 | -0.15000 | 0.660253 |
| C1 | 0.05000 | 0.71665 | -0.15000 | 0.847242 |
| C2 | 0.05000 | 0.72823 | -0.15000 | 0.735278 |

C1과 C2는 범위 중앙값을 대표 입력으로 사용했다. C2는 선정 물성 하나만 입력했다. 위 J는 MLP 예측이며 별도 MuJoCo 물리 평가 점수가 아니다.

- [신규 수집 원본](../../../data_collection/push_saltelli_compensation8_20261208/results.csv)
- [상태 및 입력별 점수 CSV](push_scores.csv)
- [모델](push_final.npz) · [학습 설정과 성능](final_training.json) · [정규화](normalization.json)
- [직접 Sobol](sobol_summary.json) · [C0/C1/C2 예측 결과](selection_c012.json)
