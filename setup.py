"""Setup configuration for COVID-19 Morocco Analytics Pipeline."""
from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [
        line.strip()
        for line in fh.readlines()
        if line.strip() and not line.startswith("#")
    ]

setup(
    name="covid19-morocco-pipeline",
    version="1.0.0",
    author="Data Engineer",
    description="End-to-end COVID-19 data pipeline for Morocco with PySpark, PostgreSQL, and Power BI",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/yourusername/covid19-morocco-pipeline",
    packages=find_packages(),
    classifiers=[
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Topic :: Scientific/Engineering :: Information Analysis",
    ],
    python_requires=">=3.10",
    install_requires=requirements,
    entry_points={
        "console_scripts": [
            "covid-pipeline=src.main:main",
        ],
    },
)
