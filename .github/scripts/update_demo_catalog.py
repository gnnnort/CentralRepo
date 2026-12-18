"""Apply a maintainer-approved new project or stable-ID project update."""

import argparse
import json
import os
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit


FIELD_LABELS = {
    "Submission Type", "Original Demo ID", "Demo Name", "Description",
    "GitHub Repository", "Demo Video", "Solution Area", "Tags", "Demo Owner",
}
SOLUTION_AREAS = {
    "Data & AI", "Data and AI", "Apps and AI", "Security",
    "Modern Work", "Azure", "Developer", "Other",
}


def parse_fields(body):
    headings = list(re.finditer(r"^### ([^\r\n]+)\r?\n", body, re.MULTILINE))
    fields = {}
    for index, heading in enumerate(headings):
        label = heading.group(1).strip()
        if label not in FIELD_LABELS:
            raise ValueError(f"Unknown submission heading: {label}. Use plain text, not Markdown headings.")
        if label in fields:
            raise ValueError(f"Duplicate submission field: {label}.")
        end = headings[index + 1].start() if index + 1 < len(headings) else len(body)
        value = body[heading.end():end].strip()
        fields[label] = "" if value == "_No response_" else value
    return fields


def field_value(fields, label, maximum, *, optional=False, multiline=False):
    value = fields.get(label, "").strip()
    if not value and not optional:
        raise ValueError(f"{label} is missing.")
    if len(value) > maximum:
        raise ValueError(f"{label} must be at most {maximum} characters.")
    if any(ord(character) < 32 and character not in "\n\r\t" for character in value):
        raise ValueError(f"{label} contains unsupported control characters.")
    if not multiline and any(character in value for character in "\r\n\t"):
        raise ValueError(f"{label} must be a single line.")
    return value


def normalize_repository(value):
    try:
        url = urlsplit(value)
        parts = [unquote(part) for part in url.path.strip("/").split("/")]
        if (url.scheme != "https" or url.hostname != "github.com" or
                url.username or url.password or url.port not in (None, 443) or len(parts) != 2):
            raise ValueError
        owner, repository = parts
        repository = re.sub(r"\.git$", "", repository, flags=re.IGNORECASE)
        if (not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}", owner) or
                not re.fullmatch(r"[a-zA-Z0-9_.-]{1,100}", repository) or repository in (".", "..")):
            raise ValueError
    except ValueError:
        raise ValueError("GitHub Repository must be an HTTPS GitHub repository URL, not a file or branch.") from None
    return f"https://github.com/{owner}/{repository}"


def validate_video(value):
    if not value:
        return ""
    try:
        url = urlsplit(value)
        if url.scheme != "https" or not url.hostname or url.username or url.password:
            raise ValueError
        url.port
    except ValueError:
        raise ValueError("Demo Video must be an HTTPS URL without embedded credentials.") from None
    return value


def apply_submission(demos, body):
    if not isinstance(demos, list) or any(not isinstance(demo, dict) for demo in demos):
        raise ValueError("The catalog must be an array of demo objects.")
    fields = parse_fields(body)
    submission_type = fields.get("Submission Type", "New project").casefold()
    if submission_type not in ("new project", "update existing project"):
        raise ValueError("Submission Type must be New project or Update existing project.")
    original_id = field_value(fields, "Original Demo ID", 100, optional=True)
    updating = submission_type == "update existing project"
    if updating and not original_id:
        raise ValueError("Original Demo ID is required for an update.")
    if not updating and original_id:
        raise ValueError("Original Demo ID is only allowed for an update.")
    target_index = None
    if updating:
        targets = [index for index, demo in enumerate(demos) if demo.get("id") == original_id]
        if len(targets) != 1:
            raise ValueError(f"Original Demo ID '{original_id}' must identify exactly one existing project.")
        target_index = targets[0]

    name = field_value(fields, "Demo Name", 100)
    description = field_value(fields, "Description", 1200, multiline=True)
    repository_url = normalize_repository(field_value(fields, "GitHub Repository", 500))
    video_url = validate_video(field_value(fields, "Demo Video", 1500, optional=True))
    solution_area = field_value(fields, "Solution Area", 50)
    if solution_area not in SOLUTION_AREAS:
        raise ValueError("Solution Area must match one of the supported solution areas.")
    tags_text = field_value(fields, "Tags", 300)
    tags = [tag.strip() for tag in tags_text.split(",") if tag.strip()]
    if not tags or len(tags) > 10 or any(len(tag) > 30 for tag in tags):
        raise ValueError("Tags must contain 1 to 10 comma-separated tags, each at most 30 characters.")
    owner = field_value(fields, "Demo Owner", 80)
    demo_id = original_id if updating else re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not demo_id:
        raise ValueError("A new Demo Name must include an English letter or number for its catalog ID.")

    for index, demo in enumerate(demos):
        if index == target_index:
            continue
        if demo.get("id") == demo_id:
            raise ValueError(f"A demo with id '{demo_id}' already exists.")
        if str(demo.get("name", "")).strip().casefold() == name.casefold():
            raise ValueError("Another project already uses this Demo Name.")
        if normalize_repository(str(demo.get("repositoryUrl", ""))).casefold() == repository_url.casefold():
            raise ValueError("This repository already exists in the catalog.")

    entry = {
        **(demos[target_index] if updating else {}),
        "id": demo_id,
        "name": name,
        "description": description,
        "solutionArea": solution_area,
        "repositoryUrl": repository_url,
        "videoUrl": video_url,
        "tags": tags,
        "owner": owner,
    }
    result = list(demos)
    if updating:
        result[target_index] = entry
    else:
        result.append(entry)
    return result, "updated" if updating else "added"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", nargs="?", default="catalog/demos.json")
    arguments = parser.parse_args()
    body = os.environ.get("ISSUE_BODY")
    if body is None:
        parser.error("ISSUE_BODY is required.")
    path = Path(arguments.catalog)
    demos, operation = apply_submission(json.loads(path.read_text(encoding="utf-8")), body)
    path.write_text(json.dumps(demos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Approved project {operation}.")


if __name__ == "__main__":
    main()
