WITH snapshots AS (
 SELECT entityId, recvTimeTs,
 MAX(CASE WHEN attrName='receivedAt' THEN CAST(attrValue AS DECIMAL(20,3)) END) AS eventTime,
 MAX(CASE WHEN attrName='linkState' THEN attrValue END) AS enlace,
 MAX(CASE WHEN attrName='reportedFrequency' THEN CAST(attrValue AS DECIMAL(10,1)) END) AS f,
 MAX(CASE WHEN attrName='reportedPulseWidth' THEN CAST(attrValue AS DECIMAL(10,1)) END) AS w,
 MAX(CASE WHEN attrName='reportedCurrent' THEN CAST(attrValue AS DECIMAL(10,1)) END) AS i
 FROM Stimulator WHERE entityId=${device:sqlstring} GROUP BY entityId, recvTimeTs
)
SELECT DISTINCT eventTime AS time, f AS `Frequencia (Hz)`, w AS `Largura (us)`, i AS `Corrente (mA)`
FROM snapshots WHERE eventTime IS NOT NULL AND enlace='connected' AND f IS NOT NULL
AND $__unixEpochFilter(eventTime) ORDER BY time ASC;
