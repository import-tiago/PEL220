WITH latest AS (
 SELECT *, ROW_NUMBER() OVER (PARTITION BY entityId, attrName ORDER BY CAST(recvTimeTs AS UNSIGNED) DESC) AS rowRank
 FROM StimulationEvent WHERE entityId LIKE 'urn:ngsi-ld:StimulationEvent:Gemeo-%'
), events AS (
 SELECT entityId,
 MAX(CASE WHEN attrName='refStimulator' THEN attrValue END) AS stimulator,
 MAX(CASE WHEN attrName='requestId' THEN attrValue END) AS pedido,
 MAX(CASE WHEN attrName='eventTime' THEN CAST(attrValue AS DECIMAL(20,3)) END) AS eventTime,
 MAX(CASE WHEN attrName='trigger' THEN attrValue END) AS origem,
 MAX(CASE WHEN attrName='rule' THEN attrValue END) AS regra,
 MAX(CASE WHEN attrName='ruleReason' THEN attrValue END) AS motivo,
 MAX(CASE WHEN attrName='outcome' THEN attrValue END) AS resultado,
 MAX(CASE WHEN attrName='latency' THEN CAST(attrValue AS UNSIGNED) END) AS latencia
 FROM latest WHERE rowRank=1 GROUP BY entityId
)
SELECT FROM_UNIXTIME(eventTime) AS instante, pedido, regra, motivo, resultado, latencia AS latencia_ms
FROM events WHERE stimulator=${device:sqlstring} AND origem='automatico' AND $__unixEpochFilter(eventTime)
ORDER BY eventTime DESC;
