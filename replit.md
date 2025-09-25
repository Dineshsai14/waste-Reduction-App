# Waste Reduction App

## Overview

The Waste Reduction App is a comprehensive food inventory management system designed to help users track their food items, reduce waste, and make informed consumption decisions. The application provides features for inventory tracking, expiration alerts, recipe suggestions based on available ingredients, waste analytics, and smart shopping list generation. Built with Flask and SQLAlchemy, it offers a complete web-based solution for personal food waste management.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture
- **Template Engine**: Jinja2 templating with Flask for server-side rendering
- **UI Framework**: Bootstrap 5.1.3 for responsive design and styling
- **Icons**: Font Awesome 6.0.0 for consistent iconography
- **Structure**: Modular template inheritance with a base template containing navigation and common elements

### Backend Architecture
- **Framework**: Flask web framework with blueprints pattern for route organization
- **Authentication**: Flask-Login for session management and user authentication
- **Password Security**: Werkzeug password hashing for secure credential storage
- **Task Scheduling**: APScheduler for background tasks like expiration notifications

### Data Storage Solutions
- **ORM**: SQLAlchemy with declarative base for database operations
- **Database Support**: Flexible database configuration supporting both PostgreSQL (production) and SQLite (development)
- **Connection Management**: Built-in connection pooling with automatic reconnection handling

### Authentication and Authorization
- **User Management**: Custom User model extending UserMixin for Flask-Login integration
- **Session Security**: Secret key-based session management with environment variable configuration
- **Access Control**: Login-required decorators protecting authenticated routes

### Core Feature Modules
- **Inventory Management**: Full CRUD operations for food items with categorization and quantity tracking
- **Expiration Tracking**: Automated monitoring of expiry dates with status indicators (fresh, expiring soon, expired)
- **Recipe Engine**: Ingredient-based recipe suggestions using available inventory items
- **Analytics Dashboard**: Consumption tracking and waste percentage calculations
- **Smart Shopping Lists**: Recommendation system based on consumption patterns
- **Barcode Integration**: Product lookup functionality with sample barcode testing

### Application Structure
- **Main Application**: Single-file Flask application (main.py) containing all models and routes
- **Template Organization**: Hierarchical template structure with specialized pages for each feature
- **Static Assets**: External CDN dependencies for CSS and JavaScript libraries
- **Configuration Management**: Environment-based configuration for database URLs and security keys

## External Dependencies

### Frontend Libraries
- **Bootstrap 5.1.3**: UI component framework and responsive grid system
- **Font Awesome 6.0.0**: Icon library for user interface elements

### Python Packages
- **Flask**: Core web framework for routing and request handling
- **Flask-SQLAlchemy**: Database ORM integration and model management
- **Flask-Login**: User session and authentication management
- **Werkzeug**: Password hashing and security utilities
- **APScheduler**: Background task scheduling for automated notifications

### Database Systems
- **Primary**: PostgreSQL (production environment via DATABASE_URL)
- **Fallback**: SQLite (development environment with local file storage)

### Development Environment
- **Session Management**: Environment variable-based secret key configuration
- **Database Configuration**: Flexible database URL configuration with automatic fallback
- **Connection Pooling**: SQLAlchemy engine options for production database management