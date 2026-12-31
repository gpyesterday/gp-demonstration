#!/usr/bin/env python3
"""도서 관리 프로그램 (로컬 JSON 파일 저장).

직접 실행하면 터미널 대화형 메뉴가 열립니다:
    python3 book_manager.py

웹 서버나 다른 스크립트에서 연동할 때는 --json 옵션을 사용합니다:
    python3 book_manager.py --json list
    python3 book_manager.py --json add --title="어린 왕자" --status="읽고 있다"
    python3 book_manager.py --json update --id=1 --status="읽었다"
    python3 book_manager.py --json delete --id=1
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

DATA_FILE = Path(__file__).resolve().parent / "books.json"
VALID_STATUSES = ("읽고 있다", "읽었다", "읽지 않았다")
MAX_TITLE_LENGTH = 200


class BookError(ValueError):
    """사용자 입력 또는 도서 상태 검증 오류."""


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def load_books(file_path: Path = DATA_FILE) -> list[dict[str, Any]]:
    if not file_path.exists():
        return []
    try:
        raw = file_path.read_text(encoding="utf-8").strip()
        if not raw:
            return []
        data = json.loads(raw)
        if not isinstance(data, list):
            raise BookError("JSON 파일 형식이 올바르지 않습니다 (배열이어야 합니다).")
        return data
    except json.JSONDecodeError as exc:
        raise BookError(f"JSON 파일을 읽을 수 없습니다: {exc}") from exc


def save_books(books: list[dict[str, Any]], file_path: Path = DATA_FILE) -> None:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(books, ensure_ascii=False, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(
        dir=str(file_path.parent),
        prefix=".books_",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
            tmp_file.write(serialized)
        os.replace(tmp_name, file_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def validate_title(title: str) -> str:
    cleaned = (title or "").strip()
    if not cleaned:
        raise BookError("도서명을 입력해 주세요.")
    if len(cleaned) > MAX_TITLE_LENGTH:
        raise BookError(f"도서명은 {MAX_TITLE_LENGTH}자 이하로 입력해 주세요.")
    return cleaned


def validate_status(status: str) -> str:
    cleaned = (status or "").strip()
    if cleaned not in VALID_STATUSES:
        allowed = ", ".join(VALID_STATUSES)
        raise BookError(f"상태는 다음 중 하나여야 합니다: {allowed}")
    return cleaned


def next_book_id(books: list[dict[str, Any]]) -> int:
    max_id = 0
    for book in books:
        book_id = book.get("id")
        if isinstance(book_id, int) and book_id > max_id:
            max_id = book_id
    return max_id + 1


def build_counts(books: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {"전체": len(books)}
    for status in VALID_STATUSES:
        counts[status] = sum(1 for book in books if book.get("status") == status)
    return counts


def list_books(status_filter: str | None = None, file_path: Path = DATA_FILE) -> dict[str, Any]:
    books = load_books(file_path)
    if status_filter and status_filter != "전체":
        validated = validate_status(status_filter)
        filtered = [book for book in books if book.get("status") == validated]
    else:
        filtered = books
    return {
        "books": filtered,
        "counts": build_counts(books),
        "statuses": list(VALID_STATUSES),
        "file": str(file_path.name),
    }


def add_book(title: str, status: str = "읽지 않았다", file_path: Path = DATA_FILE) -> dict[str, Any]:
    cleaned_title = validate_title(title)
    cleaned_status = validate_status(status)
    books = load_books(file_path)
    timestamp = now_iso()
    new_book = {
        "id": next_book_id(books),
        "title": cleaned_title,
        "status": cleaned_status,
        "created_at": timestamp,
        "updated_at": timestamp,
    }
    books.append(new_book)
    save_books(books, file_path)
    return {
        "book": new_book,
        "counts": build_counts(books),
    }


def update_book_status(book_id: int, status: str, file_path: Path = DATA_FILE) -> dict[str, Any]:
    cleaned_status = validate_status(status)
    books = load_books(file_path)
    for book in books:
        if book.get("id") == book_id:
            book["status"] = cleaned_status
            book["updated_at"] = now_iso()
            save_books(books, file_path)
            return {
                "book": book,
                "counts": build_counts(books),
            }
    raise LookupError(f"ID {book_id} 도서를 찾을 수 없습니다.")


def delete_book(book_id: int, file_path: Path = DATA_FILE) -> dict[str, Any]:
    books = load_books(file_path)
    remaining = [book for book in books if book.get("id") != book_id]
    if len(remaining) == len(books):
        raise LookupError(f"ID {book_id} 도서를 찾을 수 없습니다.")
    save_books(remaining, file_path)
    return {
        "deleted_id": book_id,
        "counts": build_counts(remaining),
    }


def prompt_status() -> str:
    print("상태를 선택하세요:")
    for idx, status in enumerate(VALID_STATUSES, start=1):
        print(f"  {idx}. {status}")
    choice = input("번호 입력 (기본 3 - 읽지 않았다): ").strip()
    if not choice:
        return "읽지 않았다"
    if choice in {"1", "2", "3"}:
        return VALID_STATUSES[int(choice) - 1]
    if choice in VALID_STATUSES:
        return choice
    raise BookError("올바른 상태 번호(1~3)를 입력해 주세요.")


def print_books(books: list[dict[str, Any]]) -> None:
    if not books:
        print("\n등록된 도서가 없습니다.")
        return
    print("\n[도서 목록]")
    print("-" * 60)
    for book in books:
        print(f"#{book['id']:<4} | {book['status']:<6} | {book['title']}")
    print("-" * 60)


def run_cli() -> None:
    print("=== 도서 관리 프로그램 (books.json) ===")
    while True:
        print("\n1. 도서 목록 보기")
        print("2. 도서 추가")
        print("3. 도서 상태 변경")
        print("4. 도서 삭제")
        print("5. 상태별 조회")
        print("0. 종료")
        menu = input("선택: ").strip()

        try:
            if menu == "1":
                data = list_books()
                print_books(data["books"])
            elif menu == "2":
                title = input("도서명: ")
                status = prompt_status()
                res = add_book(title, status)
                print(f"추가되었습니다: #{res['book']['id']} {res['book']['title']} ({res['book']['status']})")
            elif menu == "3":
                data = list_books()
                print_books(data["books"])
                if not data["books"]:
                    continue
                book_id = int(input("변경할 도서 ID: ").strip())
                status = prompt_status()
                res = update_book_status(book_id, status)
                print(f"상태가 변경되었습니다: {res['book']['title']} -> {res['book']['status']}")
            elif menu == "4":
                data = list_books()
                print_books(data["books"])
                if not data["books"]:
                    continue
                book_id = int(input("삭제할 도서 ID: ").strip())
                delete_book(book_id)
                print(f"도서 #{book_id}가 삭제되었습니다.")
            elif menu == "5":
                status = prompt_status()
                data = list_books(status_filter=status)
                print_books(data["books"])
            elif menu == "0":
                print("프로그램을 종료합니다.")
                return
            else:
                print("0~5 사이의 번호를 입력해 주세요.")
        except (BookError, LookupError, ValueError) as exc:
            print(f"오류: {exc}")


def run_json_command(args: argparse.Namespace) -> int:
    try:
        if args.command == "list":
            result = list_books(status_filter=args.status)
        elif args.command == "add":
            result = add_book(title=args.title, status=args.status)
        elif args.command == "update":
            result = update_book_status(book_id=args.id, status=args.status)
        elif args.command == "delete":
            result = delete_book(book_id=args.id)
        else:
            raise BookError("지원하지 않는 명령입니다.")
        print(json.dumps({"ok": True, **result}, ensure_ascii=False))
        return 0
    except LookupError as exc:
        print(json.dumps({"ok": False, "error": str(exc), "code": "NOT_FOUND"}, ensure_ascii=False))
        return 2
    except BookError as exc:
        print(json.dumps({"ok": False, "error": str(exc), "code": "VALIDATION_ERROR"}, ensure_ascii=False))
        return 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": f"저장소 처리 오류: {exc}", "code": "SERVER_ERROR"}, ensure_ascii=False))
        return 3


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="도서 관리 프로그램 (로컬 JSON 저장)")
    parser.add_argument("--json", action="store_true", help="JSON 형식으로 결과를 출력합니다.")
    subparsers = parser.add_subparsers(dest="command")

    list_parser = subparsers.add_parser("list", help="도서 목록 조회")
    list_parser.add_argument("--status", default=None, help="상태 필터")

    add_parser = subparsers.add_parser("add", help="도서 추가")
    add_parser.add_argument("--title", required=True, help="도서명")
    add_parser.add_argument("--status", default="읽지 않았다", help="도서 상태")

    update_parser = subparsers.add_parser("update", help="도서 상태 변경")
    update_parser.add_argument("--id", type=int, required=True, help="도서 ID")
    update_parser.add_argument("--status", required=True, help="변경할 상태")

    delete_parser = subparsers.add_parser("delete", help="도서 삭제")
    delete_parser.add_argument("--id", type=int, required=True, help="도서 ID")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.command is None:
        run_cli()
        return 0
    if args.json:
        return run_json_command(args)

    try:
        if args.command == "list":
            print_books(list_books(status_filter=args.status)["books"])
        elif args.command == "add":
            res = add_book(title=args.title, status=args.status)
            print(f"추가됨: #{res['book']['id']} {res['book']['title']} ({res['book']['status']})")
        elif args.command == "update":
            res = update_book_status(book_id=args.id, status=args.status)
            print(f"변경됨: #{res['book']['id']} {res['book']['title']} -> {res['book']['status']}")
        elif args.command == "delete":
            delete_book(book_id=args.id)
            print(f"삭제됨: #{args.id}")
        return 0
    except (BookError, LookupError) as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
