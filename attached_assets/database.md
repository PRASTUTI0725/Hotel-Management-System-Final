# Database Migration Guide

## Database Schema

This project now uses PostgreSQL database instead of JSON files for data storage:

### Tables:
1. `Admin` - Stores administrator login information
2. `Customer` - Stores customer booking information
3. `RoomType` - Stores available room types and rates
4. `MenuItem` - Stores food menu items
5. `FoodOrder` - Stores food orders linked to customer bookings

## Advantages of Using PostgreSQL

1. **Data Integrity**: Proper relationships between entities ensure data consistency
2. **Scalability**: Can handle large amounts of data efficiently
3. **Concurrent Access**: Multiple users can access the database simultaneously
4. **Backups**: Easy to create database backups
5. **Advanced Queries**: Complex data analysis with SQL

## How Food Orders Work

- Each Customer can have multiple FoodOrders
- Each FoodOrder is linked to a specific MenuItem
- When a customer is deleted, all associated food orders are automatically deleted (cascade)