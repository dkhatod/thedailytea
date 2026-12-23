"""Local test-visibility tool: the lake, the runner binding and the reports.

The lake's shape has one owner, ``schema`` (``TABLES`` and ``SCHEMA_VERSION``). This module used to
declare a second ``SCHEMA = 1`` that nothing read and that collided by name with the DDL tuple.
"""
