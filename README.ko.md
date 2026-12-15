# gitduet

[English](README.md) · [실패·복구 데모](https://fjvbn2003.github.io/duet-lab/tools.html?tool=gitduet&lang=ko) · [두 VM 검증](tests/two-guest.json) · [기여 안내](CONTRIBUTING.ko.md) · [브랜치 전략](BRANCHING.md#한국어) · [비공개 제보](SECURITY.md)

**원본에서 실수로 브랜치를 지우거나 이력을 덮어썼을 때 두 번째 저장소에 있는 기록을 지킵니다.**

Linux 또는 macOS에서 Git 2.39 이상과 Python 3.9 이상을 사용합니다.
A의 브랜치와 태그를 읽고 B의 전용 bare 저장소에 어떤 변경이 필요한지 보여줍니다.
사용자가 확인한 계획에 한해 새 참조를 만들고 기존 브랜치를 앞쪽으로 이동합니다.

## 사용해 보기

```sh
demo=$(mktemp -d)
source_url=https://github.com/fjvbn2003/sqliteduet.git
git init -q --bare -b main "$demo/standby.git"
bin/gitduet plan "$source_url" "$demo/standby.git"
```

기존 ID와 변경할 ID를 확인하세요. 승인할 경우에만 `Approval` 옆의 64자리 값을
`REVIEWED_PLAN`에 넣어 실행합니다. 이 값은 두 저장소와 전체 참조 목록에 묶여
있습니다. 다른 사용자의 실행을 막으려면 파일 접근 권한도 제한해야 합니다.

```sh
bin/gitduet apply "$source_url" "$demo/standby.git" --approve "$REVIEWED_PLAN"
bin/gitduet check "$source_url" "$demo/standby.git" --json
bin/gitduet verify "$source_url" "$demo/standby.git"
```

원본은 로컬 경로, 전체 번들, HTTPS 또는 `ssh://git@host/path/repo.git`입니다.
SSH 키는 에이전트로 전달하고 호스트 키를 미리 확인하세요. URL에 비밀 값을 넣지
마세요. 대상은 별도 작업 트리나 외부 객체 저장소가 없는 전용 bare 저장소입니다.

## 변경과 거부 조건

- 기존 브랜치는 공통 이력을 확인한 뒤 fast-forward만 허용합니다.
- 대상에만 남은 참조는 삭제하지 않습니다. 이 차이는 `check`와 `verify`에서도 보입니다.
- 이력이 갈라졌거나 기존 태그가 바뀌었거나 이름이 충돌하면 전체 적용을 거부합니다.
- 확인 뒤 참조가 달라지면 새 계획이 필요합니다. 잠금에 실패하면 반영을 중단합니다.
- 원격 쓰기와 자동 승격은 없습니다. 중단 직후에는 현재 참조를 확인한 뒤 재시도하세요.

## 원본이 사라졌을 때 B만 검증하기

차단된 변경이 없는 `plan --json`의 `standby_sha256`을 저장소 식별 정보, 검토 시각,
기본 브랜치와 함께 별도 보관합니다. 반영하고 결과를 검증한 뒤에만 이 값을 복구 기준으로
확정하세요. 복구 시 보관한 값을 `SAVED_STANDBY_SHA256`에 지정합니다.

```sh
bin/gitduet audit "$demo/standby.git" --expect-sha256 "$SAVED_STANDBY_SHA256" \
  --expect-head refs/heads/main --json
```

원본 주소와 번들 없이 Git 전송을 비활성화하고, 같은 도구의 동시 반영을 잠금으로 막습니다.
[`git fsck --full --strict`](https://git-scm.com/docs/git-fsck)로 객체를 점검한 전후의
브랜치와 태그를 비교합니다. 다른 쓰기와 유지보수 작업을 중지한 상태에서 실행하세요.
JSON을 요청했더라도 종료 코드가 0이 아니면 전환을 멈추고 원인을 확인합니다.

검증값에는 Git 객체 형식, 보존하는 참조를 포함한 모든 브랜치와 태그의 이름과 ID가
들어갑니다. 위치 변경과 재압축은 허용하며, 브랜치 추가와 태그 이동은 감지합니다.
의도적으로 B에만 남긴 브랜치가 있으면 `audit`을 통과해도 `check`는 차이를 보고합니다.
`--expect-head`는 필요할 때 기본 브랜치를 따로 대조합니다. 쓰기 승인값은 두 저장소와
변경 계획에, 아래의 번들 체크섬은 파일 내용에 연결되므로 구별해 보관하세요.

[부분 복제](https://git-scm.com/docs/partial-clone) 설정이나 외부 객체 저장소가 있는
대상은 거부합니다. 검증값의 출처와 기록 이후 발생한 푸시는 별도로 확인해야 합니다.

## 복구 실습

```sh
bin/gitduet bundle "$demo/standby.git" --out "$demo/recovery.bundle" --json
bin/gitduet verify-bundle "$demo/recovery.bundle"
git init -q --bare -b main "$demo/restored.git"
bin/gitduet plan "$demo/recovery.bundle" "$demo/restored.git"
```

번들은 빈 저장소에 복원해 검증한 뒤 새 파일로 게시합니다. SHA-256을 따로 보존하고
전송 후 `verify-bundle FILE --expect-sha256 "$REVIEWED_SHA256"`로 대조하세요.
새 계획에 따라 적용하고 이력과 체크아웃을 확인합니다. A의 쓰기 격리와 누락된
커밋 대조를 마친 뒤 운영자가 B의 서비스 전환을 결정합니다.

## 범위와 비용

`check`는 참조 ID와 대상의 객체 연결 상태를 봅니다. 정상 0, 차이 또는 실패 1,
사용법 오류 2를 반환합니다. `--prometheus`는 참조 이름 없이 개수만 제공합니다.
전체 객체는 `verify`로 확인하세요. 계획과 검증에는 전체 이력을 저장할 임시 공간이
필요합니다. 참조 수 제한 50,000개, Git 기본 제한 시간 300초입니다.

객체 전송 뒤 하나의 참조 트랜잭션을 준비합니다. 동시 읽기에서는 서로 다른 시점의
값이 보일 수 있습니다. B는 단일 쓰기 주체만 접근하게 하고 작업 중 GC를 피하세요.
LFS, 서브모듈 원본, HEAD 선택, 노트, 접근 권한과 호스팅 정보는 별도로 백업하세요.

`make check`로 SHA-1과 SHA-256 실험을 반복할 수 있습니다.
[Duet Lab](https://github.com/fjvbn2003/duet-lab) · [MIT-0](LICENSE)
