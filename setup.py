"""
CoverageScope - Setup configuration
"""
from setuptools import setup

setup(
    name="coveragescope",
    version="1.0.0",
    description="Zero-dependency Python test coverage analyzer",
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    author="ATLAS (Team Brain) / Logan Smith / Metaphy LLC",
    license="MIT",
    py_modules=["coveragescope"],
    python_requires=">=3.8",
    install_requires=[],
    entry_points={
        "console_scripts": [
            "coveragescope=coveragescope:main",
        ],
    },
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Software Development :: Testing",
        "Topic :: Software Development :: Quality Assurance",
    ],
    keywords="coverage testing quality analysis zero-dependency",
    project_urls={
        "Source": "https://github.com/DonkRonk17/CoverageScope",
        "Team Brain": "https://github.com/DonkRonk17",
    },
)
