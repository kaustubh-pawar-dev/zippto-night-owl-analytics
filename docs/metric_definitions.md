# Metric definitions

Version 2. **Headline margin figures** (for example night INR -21.52 and day INR 97.17) follow the cost sheet formula: 22% x (GMV - discount) + delivery fee, less costs. Refunds are not subtracted. The **after refunds** figures (night INR -24.36, day INR 94.88) also subtract refunds, as in the net revenue definition below.

## Order economics
| Term | Definition |
|---|---|
| GMV | Gross merchandise value of delivered orders, before discount and refunds |
| Net revenue | goods margin x (GMV - discount - refunds) + delivery fee |
| Rider cost | Cost for the order's IST hour |
| Contribution margin (CM) | Net revenue - rider cost - packaging cost |
| Fully loaded CM | CM - night store cost |
| CM % | CM / net revenue; not defined when net revenue is zero or below |
| Margin-positive | CM above zero |

## Volumes and service
| Term | Definition |
|---|---|
| Orders | Delivered genuine orders |
| AOV | GMV / orders |
| Active customers | Customers with at least one delivered order in the selection |
| Repeat rate | Customers with 2 or more delivered orders / active customers |
| On-time % | Delivered orders with actual minutes at or below promised / delivered orders with minutes |
| Night order share | Delivered night orders / delivered orders |

## Assumptions
1. Refunds reduce goods value, which applies the cost sheet formula to the negative refund rows. The alternative, deducting the full cash refund, is a sensitivity test.
2. Cancelled orders earn nothing and carry no rider or packaging cost. The data does not say whether a rider was dispatched. Charging them is a sensitivity test.
3. Night store cost applies to every night-enabled store on every night from launch to the last order date, including nights with no orders.
4. Delivery fee is used as recorded. A free-delivery fee is not recalculated.
