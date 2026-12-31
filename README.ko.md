# gitduet

[English](README.md) · [그림으로 보기](#삭제한-브랜치와-옮긴-태그) · [로컬 실습](#삭제된-브랜치에서-파일-읽기) · [실패·복구 데모](https://fjvbn2003.github.io/duet-lab/tools.html?tool=gitduet&lang=ko) · [Wiki](https://github.com/fjvbn2003/gitduet/wiki) · [기여 안내](CONTRIBUTING.ko.md) · [보안 제보](SECURITY.md) · [CI](https://github.com/fjvbn2003/gitduet/actions/workflows/ci.yml)

**원본에서 실수로 브랜치를 지우거나 이력을 덮어썼을 때 두 번째 저장소에 있는 기록을 지킵니다.**

Linux 또는 macOS에서 Git 2.39 이상과 Python 3.9 이상을 사용합니다.
A의 브랜치와 태그를 읽고 B의 전용 bare 저장소에 어떤 변경이 필요한지 보여줍니다.
사용자가 확인한 계획에 한해 새 참조를 만들고 기존 브랜치를 앞쪽으로 이동합니다.

## 삭제된 브랜치에서 파일 읽기

이 저장소의 `main`에서 **Code → Download ZIP**을 선택하세요. 압축을 풀고 `gitduet-main` 폴더에서 실행합니다. 이미 복제했다면 같은 브랜치의 최상위 폴더를 사용하세요.

임시 로컬 저장소 두 곳에서 커밋을 만들고 B로 복사한 뒤 A에서만 브랜치를 삭제합니다. 실습이 끝나면 두 저장소를 정리합니다.

```sh
python3 -B tests/demo.py --lang ko
```

예상 출력

```text
A에서 삭제한 브랜치가 B에 남았습니다. refs/heads/receipts
check 결과는 retained_refs입니다. 두 저장소의 목록이 다릅니다.
B가 삭제 전 기록과 일치합니다. order.txt에서 주문 43을 읽었습니다.
```

B에만 남은 브랜치가 있어 `check`의 종료 코드는 1입니다. 삭제 전 기록과 대조한 `audit`은 통과합니다. 파일을 확인한 뒤 A로 돌려놓을 내용을 결정하세요.

[실험 결과와 다른 방식 비교](https://fjvbn2003.github.io/duet-lab/cases/ko/gitduet.html) · [두 VM 검증](tests/two-guest.json)

### 삭제한 브랜치와 옮긴 태그

[![A에서는 retired 브랜치를 지웠지만 검토한 갱신을 적용한 B에는 그 이름이 남았습니다.](docs/recovery.ko.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=gitduet&lang=ko&step=1)

로컬 예제의 브랜치 이름은 `receipts`입니다. 아래 비교에서는 `retired`를 지우고 `stable` 태그를 옮겼습니다. B에서 브랜치를 보관해야 한다면 이름만 보지 말고 그 브랜치가 가리키는 커밋 ID도 대조하세요.

[직접 조작하기](https://fjvbn2003.github.io/duet-lab/flow.html?tool=gitduet&lang=ko&step=1) · [짧은 GIF 보기](https://fjvbn2003.github.io/duet-lab/animations/gitduet.ko.gif) · [복구 전 확인 순서](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)

## 사용해 보기

이 선택 실습은 GitHub 접속이 필요합니다. 같은 셸에서 실행하고 한 단계라도 실패하면 멈추세요.
임시 폴더 `$demo`는 확인 후 정리하세요.

```sh
demo=$(mktemp -d "${TMPDIR:-/tmp}/gitduet.XXXXXXXX")
source_url=https://github.com/fjvbn2003/sqliteduet.git
git init -q --bare -b main "${demo:?No temporary directory}/standby.git"
bin/gitduet plan "$source_url" "${demo:?No temporary directory}/standby.git"
```

기존 ID와 변경할 ID를 확인하세요. 승인할 경우에만 `Approval` 옆의 64자리 값을
`REVIEWED_PLAN`에 넣어 실행합니다. 이 값은 두 저장소와 전체 참조 목록에 묶여
있습니다. 다른 사용자의 실행을 막으려면 파일 접근 권한도 제한해야 합니다.

```sh
bin/gitduet apply "$source_url" "${demo:?No temporary directory}/standby.git" --approve "$REVIEWED_PLAN"
bin/gitduet check "$source_url" "${demo:?No temporary directory}/standby.git" --json
bin/gitduet verify "$source_url" "${demo:?No temporary directory}/standby.git"
```

원본은 로컬 경로, 전체 번들, HTTPS 또는 `ssh://git@host/path/repo.git`입니다.
SSH 키는 에이전트로 전달하고 호스트 키를 미리 확인하세요. URL에 비밀 값을 넣지
마세요. 대상은 별도 작업 트리나 외부 객체 저장소가 없는 전용 bare 저장소입니다.

## 변경과 거부 조건

- 기존 브랜치는 공통 이력을 확인한 뒤 fast-forward만 허용합니다.
- 대상에만 남은 참조는 삭제하지 않습니다. 이 차이는 `check`와 `verify`에서도 보입니다.
- 이력이 갈라졌거나 기존 태그가 바뀌었거나 이름이 충돌하면 전체 적용을 거부합니다.
  갈라진 브랜치와 바뀐 태그는 `--replace`로 지정하면 옮길 수 있습니다.
- 확인 뒤 참조가 달라지면 새 계획이 필요합니다. 잠금에 실패하면 반영을 중단합니다.
- 원격 쓰기와 자동 승격은 없습니다. 중단 직후에는 현재 참조를 확인한 뒤 재시도하세요.

### 강제 푸시한 브랜치와 옮긴 태그 반영하기

작업 브랜치 하나를 강제 푸시하면 `main`의 갱신도 함께 막힙니다. A의 변경이 의도한 것이라면
`plan`과 `apply`에 해당 참조를 지정합니다. 여러 개면 옵션을 반복합니다.

```sh
standby=/srv/git/project.git
bin/gitduet plan "$source_url" "$standby" --replace refs/heads/topic
bin/gitduet apply "$source_url" "$standby" --replace refs/heads/topic --approve "$REVIEWED_PLAN"
```

참조 트랜잭션 하나에서 기존 값에 다른 이름을 붙이고 참조를 옮깁니다.

```text
replace refs/heads/topic standby e52d5fc98078… source 4d8f45473568… old value kept as refs/gitduet/kept/heads/topic/e52d5fc98078
```

기존 커밋은 B에 남고 `git gc`를 실행해도 지워지지 않습니다. `git for-each-ref refs/gitduet/kept`로
목록을 볼 수 있습니다. `check`, `verify`, `audit`, `bundle`은 이 이름을 다루지 않으므로 번들에는
기존 커밋이 들어가지 않습니다. 이력이 바뀌어 막힌 참조가 아니면 이 옵션을 거부합니다.
보관한 이름을 지우는 명령은 없습니다.

브랜치가 이전 커밋으로 되돌아갔을 때도 같은 메시지가 나옵니다. A를 오래된 백업에서 복원한 경우일 수 있습니다.
이때는 B에 더 새로운 커밋이 있을 수 있으므로 `--replace`를 사용하지 마세요.

B에 `topic`이 남아 있으면 `topic/v2` 브랜치를 만들 수 없습니다. Git은 한 트랜잭션에서 두 이름을
바꿀 수 없어 `--replace`로도 처리하지 못합니다. A에서 `topic`을 의도적으로 삭제했다면
B에서 이름을 바꾼 뒤 새 계획을 검토하세요.

```sh
old=$(git -C "$standby" rev-parse refs/heads/topic)
git -C "$standby" update-ref "refs/gitduet/kept/heads/topic/$(printf %.12s "$old")" "$old" "" &&
  git -C "$standby" update-ref -d refs/heads/topic "$old"
```

### 형식이 어긋난 오래된 객체 받아들이기

오래된 도구가 만든 커밋이나 트리 중에는 Git이 복사는 하지만 `git fsck --strict`가 거부하는 것이 있습니다.
이런 객체가 하나라도 있으면 저장소 전체의 `plan`, `apply`, `verify`, `audit`, `bundle`이 멈춥니다.
오류에 해당 객체가 표시됩니다.

```text
gitduet: Git refused malformed objects. Review them, then see --accept-object
  object eb571d90d2e308e8746d9fc12ec2308e546e4b21 badTimezone
```

처음에는 하나만 표시되고, 그 객체를 지정하면 다음 실행에서 나머지를 20개까지 보여 줍니다.
A에서 `git cat-file -p ID`로 내용을 확인하고 전체 ID와 이유를 기록하세요. 그런 다음 객체를 읽는
모든 명령에 같은 ID를 지정합니다.

```sh
old=eb571d90d2e308e8746d9fc12ec2308e546e4b21
bin/gitduet plan "$source_url" "$standby" --accept-object "$old"
bin/gitduet apply "$source_url" "$standby" --accept-object "$old" --approve "$REVIEWED_PLAN"
bin/gitduet verify "$source_url" "$standby" --accept-object "$old"
bin/gitduet audit "$standby" --accept-object "$old" --expect-sha256 "$SAVED_STANDBY_SHA256"
bin/gitduet bundle "$standby" --accept-object "$old" --out recovery.bundle
bin/gitduet verify-bundle recovery.bundle --accept-object "$old"
```

객체가 여러 개면 옵션을 반복합니다. 받아들인 객체는 실행할 때마다 표준 오류에 출력합니다.
승인값에는 이 목록이 들어가고 `standby_sha256` 값은 목록과 관계없습니다. `check`에는 옵션이 필요 없습니다.

커밋과 태그에서 형식이 어긋난 이름, 이메일, 날짜, 시간대와 트리의 `zeroPaddedFilemode`만 받아들입니다.
지정한 객체라도 `.git`이라는 이름의 트리 항목처럼 다른 문제가 있으면 멈춥니다. Git은 커밋과 태그에서
첫 번째 문제만 알려 주므로 남은 문제가 없을 때까지 검사를 반복합니다. 나머지 객체는 모두 같은
`git fsck --full --strict` 검사를 받습니다. 이 옵션을 쓰면 전송 중이 아니라 전송이 끝난 뒤
작업용 사본에서 검사합니다.

## 원본이 사라졌을 때 B만 검증하기

차단된 변경이 없는 `plan --json`의 `standby_sha256`을 저장소 식별 정보, 검토 시각,
기본 브랜치와 함께 별도 보관합니다. 반영하고 결과를 검증한 뒤에만 이 값을 복구 기준으로
확정하세요. 복구 시 보관한 값을 `SAVED_STANDBY_SHA256`에 지정합니다.

```sh
bin/gitduet audit "${demo:?No temporary directory}/standby.git" --expect-sha256 "$SAVED_STANDBY_SHA256" \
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

**태그 변경이 거절되면 새 브랜치는 어떻게 될까요?** 기존 태그를 옮기는 변경과
새 브랜치를 한 묶음으로 보냈습니다. B에는 원래 태그가 남았고 새 브랜치도 생기지 않았습니다.
묶음 파일을 지우고 네트워크를 쓸 수 없는 환경에서 `audit`을 실행했습니다.
브랜치와 태그 세 개가 모두 확인됐습니다. 브랜치 하나를 지우자 같은 검사가 실패했습니다.
[SHA-1](tests/ubuntu/sha1.json) · [SHA-256](tests/ubuntu/sha256.json) ·
[HTTPS 전송과 사본 검사](tests/ubuntu/two-guest.json)

## 복구 실습

```sh
bin/gitduet bundle "${demo:?No temporary directory}/standby.git" --out "$demo/recovery.bundle" --json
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

`timeout` 등이 보내는 `SIGTERM`이나 `SIGHUP`을 받으면 Git을 멈추고 작업용 사본을 지운 뒤 그 신호로
종료합니다. `apply`가 이미 B에 쓰고 있으면 그 Git 단계는 끝까지 마칩니다. 이때 참조는 모두 이전 값이거나
모두 새 값입니다. 다시 실행하기 전에 확인하세요. `systemctl stop`은 기본 설정에서 Git에도 직접 신호를
보내므로 B에 쓰다 만 `objects/pack/tmp_pack_*` 파일이 남을 수 있습니다. 서비스에 `KillMode=mixed`를
지정하면 gitduet만 신호를 받습니다.

`SIGKILL`을 받거나 전원이 꺼지면 작업용 사본이 남습니다. 전체 이력이 들어 있을 수 있습니다.
`bundle`은 `--out` 옆의 `.gitduet-*` 디렉터리를 사용합니다. 같은 디렉터리에 출력하는 다음 `bundle`에서
하루가 지난 것이 있으면 이름을 알려 주고 지우지는 않습니다. 다른 명령은 `TMPDIR`을 사용합니다.

`refs/heads/`와 `refs/tags/` 밖의 참조는 무시합니다. `git filter-branch`가 A에 남기는
`refs/original/` 백업도 여기에 해당합니다.
LFS, 서브모듈 원본, HEAD 선택, 노트, 접근 권한과 호스팅 정보는 별도로 백업하세요.

`make check`로 SHA-1과 SHA-256 실험을 반복할 수 있습니다.
[Duet Lab](https://github.com/fjvbn2003/duet-lab) · [MIT-0](LICENSE)

위 실습은 `main` 기준입니다. [오프라인 묶음 v0.1.0-rc.2](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2)에는 이전 버전의 `gitduet`이 들어 있습니다. 그 묶음에서는 동봉한 안내를 따르세요.

같은 시리즈의 두 노드 도구: [pgduet](https://github.com/fjvbn2003/pgduet/blob/main/README.ko.md) (PostgreSQL) · [mariaduet](https://github.com/fjvbn2003/mariaduet/blob/main/README.ko.md) (MariaDB) · [valkeyduet](https://github.com/fjvbn2003/valkeyduet/blob/main/README.ko.md) (Valkey) · [clickduet](https://github.com/fjvbn2003/clickduet/blob/main/README.ko.md) (ClickHouse) · [etcdduet](https://github.com/fjvbn2003/etcdduet/blob/main/README.ko.md) (etcd) · [weedduet](https://github.com/fjvbn2003/weedduet/blob/main/README.ko.md) (SeaweedFS) · [sqliteduet](https://github.com/fjvbn2003/sqliteduet/blob/main/README.ko.md) (SQLite) · [couchduet](https://github.com/fjvbn2003/couchduet/blob/main/README.ko.md) (CouchDB) · [natsduet](https://github.com/fjvbn2003/natsduet/blob/main/README.ko.md) (NATS JetStream) · [s3duet](https://github.com/fjvbn2003/s3duet/blob/main/README.ko.md) (S3) · [ociduet](https://github.com/fjvbn2003/ociduet/blob/main/README.ko.md) (OCI 이미지). [Duet Lab](https://github.com/fjvbn2003/duet-lab/blob/main/README.ko.md)에서 전체 도구를 비교하고 오프라인 묶음을 받을 수 있습니다.

[설치와 롤백](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.ko.md) · [문제 제보와 시험 결과 공유](https://github.com/fjvbn2003/gitduet/issues/new/choose) · [브랜치 전략](BRANCHING.md#한국어) · [변경 기록](CHANGELOG.md) · [비공개 제보](SECURITY.md)
