# PaySplit — Tools and Technology Choices

## Overview

PaySplit was developed as a backend API for automating salary allocation, savings, and beneficiary transfers. The technology choices were based on API development, relational data management, financial transaction integrity, authentication, and third-party payment integration.

## Programming Language

**Python**

Python was selected because of its readability, mature backend ecosystem, and support for asynchronous programming and API development.

## Backend Framework

**FastAPI**

FastAPI was selected for its asynchronous request handling, Pydantic-based validation, automatic OpenAPI documentation, and dependency injection.

## Database and ORM

**PostgreSQL and SQLAlchemy**

PostgreSQL was selected as the relational database because financial records require reliable transactions, constraints, and consistent data relationships.

SQLAlchemy provides database models and asynchronous database operations. Alembic manages database schema changes through migrations.

## Authentication

**Supabase Auth**

Supabase Auth handles user authentication and identity verification. The API uses authenticated user information to associate requests with application records.

## Financial Service Integrations

**Monnify**

Monnify was selected for Nigerian banking operations, including reserved salary collection accounts, bank account validation, and beneficiary disbursements.

**Dojah**

Dojah was integrated for BVN verification and liveness checks as part of the application's KYC workflow.

**Flutterwave**

Flutterwave credentials and integration support are present in the project. Its role should be distinguished from the Monnify payment flows currently implemented.

## Testing

**Pytest and Pytest-Asyncio**

Pytest is used for automated testing. Pytest-Asyncio supports testing asynchronous Python functionality.

## Development and API Documentation

**Visual Studio Code**

Visual Studio Code was used as the development environment.

**Swagger UI and OpenAPI**

FastAPI generates an OpenAPI specification and provides interactive API documentation through Swagger UI. This makes it easier to inspect and exercise API endpoints.

## Database Hosting

**Neon PostgreSQL**

Neon provides the hosted PostgreSQL database used during development and testing.

## Sandbox and Testing Environments

The Dojah and Monnify sandbox environments were used to exercise supported provider integrations without relying on live financial transactions.

Sandbox responses do not establish that production accounts, approvals, or live disbursements are enabled.

## Architectural Approach

PaySplit follows a modular monolithic architecture. API routes, database models, validation schemas, core configuration, and business services are separated into dedicated modules.

This keeps related responsibilities organized while allowing the application to run as one deployable backend service.

Financial allocation calculations are separated from API route handling. Ledger entries provide an auditable record of financial movements, while provider references and idempotency mechanisms help protect against duplicate processing.

## Summary

The selected tools provide a practical foundation for building a modular, asynchronous financial backend with relational persistence, authentication, provider integrations, automated API documentation, and testable business logic.
