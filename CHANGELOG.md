# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to Semantic Versioning.

## [Unreleased]

### Added

- A Python 3.12 package baseline, source-to-document mapping, change-impact analysis, and source-linked draft proposal reporting for KAN-30.
- Scoped GitHub, Jira, and Confluence adapter prototypes, bounded request retries, conflict checks, independent read-back components, and fake-platform tests.
- Read-only proposal and gated post-merge workflow definitions; publishing remains disabled and is not a complete live synchronization implementation.
- Requirements, architecture, design review, implementation plan, review, verification, release, and project-tracking documentation.

### Changed

- Clarified draft/approval handling and required verification of approval state in the synchronization process documentation.
- Documented that FR-4/S4 remains incomplete: the publisher does not write Confluence, candidate document diffs and deployment prerequisite I9 remain unresolved, and no live product-document synchronization is claimed.
