# Viewer와 장면 증거

최종 Saltelli 점수 범주별 대표 조건은 `representative_conditions_and_scores.csv`에 기록했다. 점수 범주를 새 성공판정으로 바꾸지 않았다. 재생은 원래 데스크톱의 저장scene/trajectory가필요하다. ZIP에는대용량trajectory전체를포함하지않았고본작업에서Viewer를실행하거나캡처하지않았다.

확인 가능한 기존 캡처:

| 원본 PNG | 식별 근거 | 버전/주의 |
|---|---|---|
| analysis/desktop_redesign_20261206T043651Z/viewer_lift.png | 동폴더viewer_capture.log: lift_S000_C0,J0.7153074891 | 11월24일구MLP평가의저장재생. 화면프레임은초기접근이고표시J는최종저장점수 |
| analysis/desktop_redesign_20261206T043651Z/viewer_push.png | 동로그: push_7m_s,J0.4628864691 | 속도7m/s탐색파일럿.최종0.05–2m/s본수집결과가아님 |
| analysis/desktop_revision_20261206/viewer_final_lift.png | final_lift_render.log+REPORT: lift_S000_C0,J0.7153074891 | 저장재생·충돌형상개발Viewer |
| analysis/desktop_revision_20261206/viewer_final_push.png | final_push_render.log+REPORT: push_S000_C0,J0.7979669414 | 구11월평가·충돌형상개발Viewer.최신8mm결과아님 |
| analysis/desktop_revision_20261206/viewer_lift.png,viewer_push.png | 동폴더Viewer개발기록 | 일반개발화면.특정최종점수범주를단정하지않음 |

원본 경로앞에 ZIP의`sources/`를 붙이면 복사본 위치다. 로봇/테이블/시편구성을보여주지만프레임의동작단계와최종J를혼동하지않는다. 로봇모델참고이미지는`sources/robot_models/mujoco_menagerie/agilex_piper/piper.png`다.

Push 상향 보정/수평목표 파일럿의기존XZ궤적그림과원본분석표를함께포함했다. 최신3Task의최종성공·실패를모두보여주는Trajectory이미지세트는없다. 새그림·스크린샷을임의로만들어기존자료처럼표현하지않았다.
