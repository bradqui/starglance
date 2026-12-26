# Korean (`ko`)

Translated by a machine on 2026-12-24 and waiting for somebody who speaks Korean and plays the game to read it through. The file is `web/src/lang/ko.json`. See [README.md](README.md) for how to help.

Sentences are 합니다체, as the game and Windows use. Labels and buttons are noun forms (저장, 열기). A person's name takes 님. After a value the app fills in, a noun follows where it can (`{version} 버전이`), so no particle has to guess. Pair forms such as 을(를) remain only after names people typed.

## Terms

| English | Korean |
|---|---|
| cockpit / fleet / hub / agent | 조종석 / 함대 / 허브 / 에이전트 |
| org / member / officer / admin / rank | 조직 / 멤버 / 간부 / 관리자 / 계급 |
| wing / wingmates | 편대 / 편대원 |
| standing wing / pick-up wing | 상설 편대 / 임시 편대 |
| op | 작전 |
| commander / deputy / lead | 지휘관 / 부지휘관 / 리더 |
| team / slot / reserve / waitlist | 팀 / 슬롯 / 예비 / 대기 명단 |
| prep | 채비 |
| ready check / ready | 준비 확인 / 준비 완료 |
| Go | 개시 |
| after-action report | 작전 결과 보고서 |
| Actions / use an action | 액션 / 액션을 사용하다 |
| guarded actions | 보호 액션 |
| Full control | 전체 제어 |
| layout / theme / design / look | 레이아웃 / 테마 / 디자인 / 모양 |
| Center stage / Grid / Context deck / Custom | 센터 스테이지 / 그리드 / 상황별 덱 / 사용자 지정 |
| panel / gauge / part | 패널 / 게이지 / 부품 |
| roster / Cards | 명단 / 카드 |
| Settings' tabs | 모양 / 레이아웃 / 표시 / 알림 / 에이전트 |
| warning / caution | 경고 / 주의 |
| device / pairing | 기기 / 페어링 |
| link this PC / unlink | 이 PC 연결 / 연결 해제 |
| sign in / sign out | 로그인 / 로그아웃 |
| passphrase | 암호 문구 |
| tray | 트레이 |
| keep it to myself | 나만 보기 |
| ship / hull / shields | 함선 / 선체 / 방어막 |
| quantum travel | 퀀텀 이동 |
| landing gear | 랜딩 기어 |
| coupled / decoupled | 커플드 / 디커플드 |
| countermeasures / decoys / noise | 기만체 / 유인체 / 노이즈 |
| armistice zone | 휴전 지대 |
| contract / objective | 계약 / 목표 |
| incapacitated | 행동 불능 |
| Tools | 도구 |
| Quarry / Refinery / Market / Requisitions / Ledger (the tools' names) | 채광장 / 정제소 / 마켓 / 조달 / 장부 |
| session, run (a mining session) | 세션 (채광 세션) |
| records / history (in Tools) | 기록 / 내역 |
| job (a refinery job) | 작업 |
| process / yield / in / back / collected | 정제 방식 / 산출량 / 투입 / 회수 / 수령함 |
| ore / refined / material | 광석 / 정제됨 / 재료 |
| inert (inert material) | 불활성 / 불활성 물질 |
| quality | 품질 |
| bag (mining bag) / crate | 가방 / 상자 |
| rack / on the rack / stowed / detach | 거치대 / 거치대에 장착 / 보관 / 분리 |
| bag slots | 가방 슬롯 |
| carrier (a ship that only carries bags) | 운반선 |
| hold (a ship's own) / a station's inventory | 화물칸 / 인벤토리 |
| station | 정거장 |
| Update contents | 내용물 업데이트 |
| Capture Cargo / screenshot | 화물 캡처 / 스크린샷 |
| unload | 하역 |
| your rates / unrated | 내 단가 / 단가 없음 |
| list / line | 목록 / 항목 |
| met (a line you have all of) / counted for a list | 충족됨 / 목록에 반영 |
| stop (a place the plan goes to) / plan | 경유지 / 계획 |
| buy / rent / craft / mine | 구매 / 대여 / 제작 / 채광 |
| bought / looted / mined | 구매 / 습득 / 채광 |
| recipe / blueprint / reputation | 제작법 / 설계도 / 평판 |
| shop / price lists | 상점 / 가격표 |
| used / sold / handed in / lost | 사용함 / 판매함 / 납품함 / 잃음 (an amount lost: 손실) |
| Gone (what left your hands) | 이제 없는 것 |
| on its way (ore that becomes a material) | 확보 예정 |
| entered / assumed / seen in the game | 입력 / 추정 / 게임에서 확인 |

Chips that are already short forms keep their Latin letters: NAV, SCM, QT, the warning codes, ETA. So do the small tiles in the Market and the Ledger (SHIP, FPS, ARM, ITEM, BAG, CRATE, JOB), SCU, cSCU and aUEC, and a time typed as the refinery terminal writes it (9h 20m).

A tool's name is filled into sentences, so they are built so no particle has to guess: `{tool}에서`, `{tool} 열기`, `{tool} 도구를 열면`.

## What to read first

1. **The trust questions:** Full control, Actions from a fleet's page, the link and pairing warnings, Discord sign-in.
2. **채비 for prep.** It's short and stands apart from 준비 확인, but 사전 준비 is more usual in software.
3. **간부 for officer and 조직 for org.** 조직 is the game's word. Players may say 오그 or 클랜.
4. **보호 액션 for guarded actions,** and 개시 for the Go button.
5. **The layouts' and designs' names written in Hangul:** 센터 스테이지, 상황별 덱, 프리시전, 홀로, 글라스.
6. **Windows' and Discord's own words,** which were written from memory of their Korean interfaces.
7. **Colors:** 황색, 적색 and 녹색 for status, while the wing colors use 호박색 and 초록.
8. **Tight labels:** the roster's tags (휴전, 금지, 서버, 부상) and 방어막 on a narrow card.
9. **The tools' names:** 채광장 (Quarry), 정제소 (Refinery), 마켓 (Market), 조달 (Requisitions) and 장부 (Ledger). They stand in the top bar's pick list and inside sentences.
10. **가방 for a mining bag.** The game's item is 광물 포드 (Ore Pod); English Starglance says bag, as players do. If Korean players say 포드 or 백, change it everywhere.
11. **재료 for material.** The game has 원료, 소재 and 자원 in different places; 재료 is what crafting games usually say.
12. **Tools' words a miner would know better:** 하역 (unload), 보관 (stowed), 거치대에 장착 (on the rack), 운반선 (carrier), 산출량 (yield), 정제 방식 (process), 습득 (looted), 충족됨 (met), 목록에 반영 (counted for a list), 경유지 (stop), 내 단가 (your rates).
13. **What can't be undone in Tools:** removing a ship or bags with what's aboard (the sentences that end 채광한 양은 그대로 집계됩니다), starting new records, and switching UEX's price lists on and off.
14. **내역 for History inside Tools,** because 기록 there is your records. Elsewhere history is still 기록.
