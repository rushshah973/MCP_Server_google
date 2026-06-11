from docs_tools import parse_inline, markdown_to_google_docs_requests

def test_parse_inline():
    print("Testing parse_inline...")
    runs = parse_inline("This is **bold** and *italic* text.")
    print("Runs:", runs)
    assert len(runs) == 5
    assert runs[1] == {'text': 'bold', 'bold': True, 'italic': False}
    assert runs[3] == {'text': 'italic', 'bold': False, 'italic': True}
    print("parse_inline passed!\n")

def test_markdown_to_google_docs_requests():
    print("Testing markdown_to_google_docs_requests...")
    md_text = (
        "# Heading 1\n"
        "Some text with **bold**.\n"
        "* Bullet 1\n"
        "  * Sub-bullet\n"
        "1. Numbered 1"
    )
    plain_text, requests = markdown_to_google_docs_requests(md_text, start_index=1)
    
    print("Plain text:")
    print(repr(plain_text))
    print("\nRequests:")
    for r in requests:
        print(r)
        
    # Check that plain text matches the stripped/processed text
    expected_plain_text = (
        "Heading 1\n"
        "Some text with bold.\n"
        "Bullet 1\n"
        "\tSub-bullet\n"
        "Numbered 1\n"
    )
    assert plain_text == expected_plain_text
    
    # Check paragraphs styles and bullet creations
    # Heading 1 range is 1 to 11
    assert any(
        r.get('updateParagraphStyle', {}).get('paragraphStyle', {}).get('namedStyleType') == 'HEADING_1'
        and r.get('updateParagraphStyle', {}).get('range', {}).get('startIndex') == 1
        and r.get('updateParagraphStyle', {}).get('range', {}).get('endIndex') == 11
        for r in requests
    )
    
    # Bold range is in the second paragraph
    # Second paragraph starts at 11. "Some text with bold.\n" -> "Some text with " (15 chars) -> bold starts at 11 + 15 = 26
    # "bold" is 4 chars -> ends at 30
    assert any(
        r.get('updateTextStyle', {}).get('textStyle', {}).get('bold') is True
        and r.get('updateTextStyle', {}).get('range', {}).get('startIndex') == 26
        and r.get('updateTextStyle', {}).get('range', {}).get('endIndex') == 30
        for r in requests
    )
    
    # Bullet list item 1
    # Bullet 1 paragraph starts at 32 (11 + 21). "Bullet 1\n" is 9 chars -> ends at 41
    assert any(
        r.get('createParagraphBullets', {}).get('bulletPreset') == 'BULLET_DISC_CIRCLE_SQUARE'
        and r.get('createParagraphBullets', {}).get('range', {}).get('startIndex') == 32
        and r.get('createParagraphBullets', {}).get('range', {}).get('endIndex') == 41
        for r in requests
    )
    
    # Nesting list item
    # Sub-bullet paragraph starts at 41. It has 1 tab prepended, so length is 1 + 10 + 1 = 12 -> ends at 53
    # Check that it gets the bullet formatting
    assert any(
        r.get('createParagraphBullets', {}).get('bulletPreset') == 'BULLET_DISC_CIRCLE_SQUARE'
        and r.get('createParagraphBullets', {}).get('range', {}).get('startIndex') == 41
        and r.get('createParagraphBullets', {}).get('range', {}).get('endIndex') == 53
        for r in requests
    )
    
    print("markdown_to_google_docs_requests passed!")

if __name__ == "__main__":
    test_parse_inline()
    test_markdown_to_google_docs_requests()
