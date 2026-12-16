WITH snapshots AS (
 SELECT entityId, recvTimeTs,
 MAX(CASE WHEN attrName='receivedAt' THEN CAST(attrValue AS DECIMAL(20,3)) END) AS eventTime,
 MAX(CASE WHEN attrName='reportedState' THEN attrValue END) AS estado,
 MAX(CASE WHEN attrName='linkState' THEN attrValue END) AS enlace
 FROM Stimulator WHERE entityId=${device:sqlstring} GROUP BY entityId, recvTimeTs
)
SELECT DISTINCT eventTime AS time,
 CASE WHEN enlace='connected' THEN estado ELSE 'SEM_DADOS' END AS `Estado informado`,
 enlace AS Enlace
FROM snapshots WHERE eventTime IS NOT NULL AND $__unixEpochFilter(eventTime) ORDER BY time ASC;
