from PyQt6.QtWidgets import QDialog, QVBoxLayout, QTextBrowser, QPushButton, QHBoxLayout
from PyQt6.QtCore import Qt
from pathlib import Path
import markdown_it

class UserGuideDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("User Guide - OD Matrix Estimator")
        self.setMinimumSize(900, 700)
        self.resize(1000, 800)
        
        self.layout = QVBoxLayout(self)
        
        # Text Browser to display HTML
        self.text_browser = QTextBrowser()
        self.text_browser.setOpenExternalLinks(True)
        self.layout.addWidget(self.text_browser)
        
        # Load Content
        self.load_guide()
        
        # Button Bar
        btn_layout = QHBoxLayout()
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        btn_layout.addStretch()
        btn_layout.addWidget(btn_close)
        self.layout.addLayout(btn_layout)
        
    def load_guide(self):
        try:
            # Locate user_guide.md using utility
            from od_matrix_app.utils import get_resource_path
            guide_path_str = get_resource_path("od_matrix_app/resources/user_guide.md")
            guide_path = Path(guide_path_str)
            
            if not guide_path.exists():
                self.text_browser.setText("<h1>Error</h1><p>User Guide file not found.</p>")
                return
                
            with open(guide_path, "r", encoding="utf-8") as f:
                md_text = f.read()
                
            # Convert Markdown to HTML
            md = markdown_it.MarkdownIt()
            html_content = md.render(md_text)
            
            # Basic Styling
            styled_html = f"""
            <html>
            <head>
                <style>
                    body {{ font-family: sans-serif; line-height: 1.6; padding: 20px; color: #333; }}
                    h1 {{ color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }}
                    h2 {{ color: #2980b9; margin-top: 30px; border-bottom: 1px solid #eee; }}
                    h3 {{ color: #16a085; margin-top: 20px; }}
                    code {{ background-color: #f8f9fa; padding: 2px 4px; border-radius: 4px; font-family: monospace; }}
                    pre {{ background-color: #f8f9fa; padding: 15px; border-radius: 5px; border: 1px solid #e1e4e8; overflow-x: auto; }}
                    ul {{ margin-bottom: 15px; }}
                    li {{ margin-bottom: 5px; }}
                    .warning {{ color: #e74c3c; font-weight: bold; }}
                </style>
            </head>
            <body>
                {html_content}
            </body>
            </html>
            """
            
            self.text_browser.setHtml(styled_html)
            
        except Exception as e:
            self.text_browser.setText(f"<h1>Error</h1><p>Failed to load guide: {str(e)}</p>")
