WITH latest AS (
 SELECT *, ROW_NUMBER() OVER (PARTITION BY entityId, attrName ORDER BY CAST(recvTimeTs AS UNSIGNED) DESC) AS rowRank
 FROM StimulationEvent WHERE entityId LIKE 'urn:ngsi-ld:StimulationEvent:Gemeo-%'
), events AS (
 SELECT entityId,
 MAX(CASE WHEN attrName='refStimulator' THEN attrValue END) AS stimulator,
 MAX(CASE WHEN attrName='requestId' THEN attrValue END) AS pedido,
 MAX(CASE WHEN attrName='eventTime' THEN CAST(attrValue AS DECIMAL(20,3)) END) AS eventTime,
 MAX(CASE WHEN attrName='eventType' THEN attrValue END) AS comando,
 MAX(CASE WHEN attrName='requestedFrequency' THEN attrValue END) AS rf,
 MAX(CASE WHEN attrName='requestedPulseWidth' THEN attrValue END) AS rw,
 MAX(CASE WHEN attrName='requestedCurrent' THEN attrValue END) AS ri,
 MAX(CASE WHEN attrName='reportedFrequency' THEN attrValue END) AS pf,
 MAX(CASE WHEN attrName='reportedPulseWidth' THEN attrValue END) AS pw,
 MAX(CASE WHEN attrName='reportedCurrent' THEN attrValue END) AS pi,
 MAX(CASE WHEN attrName='bridgeResult' THEN attrValue END) AS ponte,
 MAX(CASE WHEN attrName='outcome' THEN attrValue END) AS resultado,
 MAX(CASE WHEN attrName='latency' THEN CAST(attrValue AS UNSIGNED) END) AS latencia,
 MAX(CASE WHEN attrName='stimulating' THEN attrValue END) AS estimulando,
 MAX(CASE WHEN attrName='timeToStimulation' THEN CAST(attrValue AS UNSIGNED) END) AS ate_estimular
 FROM latest WHERE rowRank=1 GROUP BY entityId
)
SELECT FROM_UNIXTIME(eventTime) AS instante, pedido, comando,
 CONCAT(rf, ' Hz / ', rw, ' us / ', ri, ' mA') AS solicitado,
 CONCAT(pf, ' Hz / ', pw, ' us / ', pi, ' mA') AS aceito,
 ponte, resultado, latencia AS latencia_ms, estimulando, ate_estimular AS ate_estimular_ms
FROM events WHERE stimulator=${device:sqlstring} AND $__unixEpochFilter(eventTime)
ORDER BY eventTime DESC;
