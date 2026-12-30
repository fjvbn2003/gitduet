# gitduet 기여 안내

[English](CONTRIBUTING.md) · [브랜치와 릴리스](BRANCHING.md) · [비공개 제보](SECURITY.md)

`main`은 정상적으로 전진할 수 있지만 태그 `v1`이 다른 커밋을 가리킵니다.
이때 대기 저장소의 `main`은 어느 커밋에 남아야 할까요?

## 태그 하나가 바뀌었을 때

Linux나 macOS에서 Python 3.9 이상과 Git 2.39 이상을 사용합니다.
저장소 최상위에서 [이 시험](tests/test_mirror.py)을 먼저 실행하세요.

```sh
python3 -B -m unittest discover -s tests -p test_mirror.py -k test_rewritten_tag -k test_fixture_commands
```

첫 시험은 임시 저장소에서 태그를 옮깁니다. 전송 계획의 `blocked`에는
`refs/tags/v1`만 나옵니다. 적용이 거절된 뒤에는 **브랜치까지** 이전 값을
유지해야 합니다. 다른 시험에서는 셸이 가리키는 저장소와 인덱스가 따로 있어도
시험용 Git 명령이 자기 저장소를 선택하는지 확인합니다.

## 원본 없이 B만 검사하기

```sh
make integration
```

[통합 시험](tests/integration.py)은 임시 디렉터리에 원본, 대기 저장소와
번들을 만듭니다. GitHub 계정이나 컨테이너 없이 실행할 수 있습니다.

- 태그 `release/1`과 새 브랜치 `extra`를 한꺼번에 보냅니다. 태그 이동이 막히면
  `extra`도 만들어지지 않아야 합니다.
- 번들을 지우고 원본 경로를 바꾼 뒤에도 B에서 승인한 기록을 확인할 수 있어야 합니다.
  B에서 `feature/fix`를 지우면 같은 검사가 실패해야 합니다.

성공하면 `sha1`과 `sha256`으로 시작하는 줄이 한 줄씩 나옵니다.
한쪽만 보이면 `git --version`과 실패한 명령을 알려 주세요.
[두 VM에서 확인한 브랜치와 태그](https://fjvbn2003.github.io/duet-lab/cases/ko/gitduet.html#ubuntu)도 비교해 보세요.

## 시작하기

1. [이슈 목록](https://github.com/fjvbn2003/gitduet/issues)에서 같은 작업을 확인하세요.
   사용한 버전, 명령, 예상 결과와 실제 결과를 합성 데이터로 적어 주세요.
2. 포크의 최신 `main`에서 작은 작업 브랜치를 만드세요.
3. 아래 오프라인 검사를 실행하세요. 버그가 있다면 먼저 시험으로 재현한 뒤 고치세요.
4. 시험 데이터로 변경 동작을 확인하고 원본의 `main`으로 PR을 보내세요.
   데이터에 미치는 영향, 테스트 결과, 이전 버전 호환성과 되돌리는 절차를 적어 주세요.
   초안 PR로 일찍 피드백을 받아도 좋습니다.

## 오프라인 검사

```sh
make lint test
```

`tests/test_demo.py`에서 빈 홈 디렉터리로 실습을 실행하고 [한국어](README.ko.md)와 [영어](README.md) 안내의 출력과 대조합니다. 동작이 달라졌다면 `python3 -B tests/demo.py`와 `python3 -B tests/demo.py --lang ko`를 각각 실행하고 결과와 이유를 두 문서에 함께 반영하세요. 실제 주소나 인증 정보는 예제에 넣지 마세요.

## 안전 기준

서비스 노드는 두 개로 유지합니다. 별도 관찰자는 테스트 결과만 수집합니다.
상태 이상을 감지해도 자동으로 쓰기 노드를 승격하거나 교체하거나 지우지 않습니다.
복구 변경에는 거부되는 경우, 성공하는 경우, 중단 후 재시도를 포함하세요.
판단할 수 없을 때에는 양쪽 원본을 보존하세요. 공개 자료에서 식별자, 인증 정보,
내부 주소와 로컬 경로를 제거하세요. 취약점은 [비공개 절차](SECURITY.md)로 알려 주세요.
