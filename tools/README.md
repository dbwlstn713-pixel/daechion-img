# daechion-img

대치온(학원 관리 서비스)에 질의응답 답변·과제 피드백 그림을 등록할 때 잠깐 쓰는 **임시 그림 저장소**입니다.

- 대치온은 `img/` 아래 그림 주소를 받아 자기 저장소로 복사해 갑니다. 이곳의 파일은 원본이 아닙니다.
- 그림에는 학생 이름을 넣지 않고, 파일 이름은 무작위 문자열입니다.
- `img/` 아래 파일은 올린 지 2일이 지나면 삭제합니다(`python tools/publish.py --cleanup`).
- `tools/`: 그림 만들기(`render_answer.py`, `render_feedback.py`), 준비(`setup.sh`), 올리기·정리(`publish.py`).
