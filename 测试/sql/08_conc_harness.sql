-- =====================================================================
-- 并发测试支撑：跨会话结果登记表与语句执行器
-- 并发用例由两个独立的 mysql 会话同时执行，它们各自把结果写进 zz_conc，
-- 断言由运行器在两侧都结束后统一判定。zz_conc 用 MyISAM，回滚不会清掉登记。
-- =====================================================================
SET NAMES utf8mb4;

DROP TABLE IF EXISTS zz_conc;
CREATE TABLE zz_conc (
    tag    VARCHAR(40)  NOT NULL COMMENT '并发用例标签',
    sid    VARCHAR(8)   NOT NULL COMMENT '会话标识',
    step   VARCHAR(20)  NOT NULL COMMENT '步骤名',
    ok     TINYINT      NOT NULL DEFAULT 0 COMMENT '1 成功 0 失败',
    msg    VARCHAR(300) NOT NULL DEFAULT '' COMMENT '报错原文或观测值',
    ts     DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '登记时间',
    PRIMARY KEY (tag, sid, step)
) ENGINE=MyISAM DEFAULT CHARSET=utf8mb4 COMMENT='并发用例的跨会话登记表（非事务表）';

DROP PROCEDURE IF EXISTS hg_txn;
DROP PROCEDURE IF EXISTS hg_value;
DROP PROCEDURE IF EXISTS hg_note;
DROP PROCEDURE IF EXISTS hg_wait;

DELIMITER $$

-- 以"一次业务一个事务"的方式执行：开事务、执行、提交，出错整笔回滚后登记
-- 过程本身不开事务，事务边界由调用方划定（设计说明书 6.4），并发用例据此复现真实用法
CREATE PROCEDURE hg_txn(IN p_tag VARCHAR(40), IN p_sid VARCHAR(8),
                        IN p_step VARCHAR(20), IN p_sql TEXT)
BEGIN
    DECLARE v_msg VARCHAR(300) DEFAULT '';

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_msg = MESSAGE_TEXT;
        ROLLBACK;
        INSERT INTO zz_conc (tag, sid, step, ok, msg)
        VALUES (p_tag, p_sid, p_step, 0, LEFT(IFNULL(v_msg, ''), 290))
        ON DUPLICATE KEY UPDATE ok = 0, msg = VALUES(msg), ts = NOW(3);
    END;

    START TRANSACTION;
    SET @hg_sql = p_sql;
    PREPARE hg_st FROM @hg_sql;
    EXECUTE hg_st;
    DEALLOCATE PREPARE hg_st;
    COMMIT;

    INSERT INTO zz_conc (tag, sid, step, ok, msg)
    VALUES (p_tag, p_sid, p_step, 1, '')
    ON DUPLICATE KEY UPDATE ok = 1, msg = '', ts = NOW(3);
END$$

-- 等待另一个会话的某一步登记完成，最多等 5 秒；用于让"先加锁、后抢锁"的次序确定下来
CREATE PROCEDURE hg_wait(IN p_tag VARCHAR(40), IN p_wait_sid VARCHAR(8),
                         IN p_wait_step VARCHAR(20), IN p_self VARCHAR(8))
BEGIN
    DECLARE v_n INT DEFAULT 0;
    DECLARE v_tick INT DEFAULT 0;

    WHILE v_n = 0 AND v_tick < 100 DO
        SELECT COUNT(*) INTO v_n FROM zz_conc
         WHERE tag = p_tag AND sid = p_wait_sid AND step = p_wait_step;
        IF v_n = 0 THEN
            DO SLEEP(0.05);
            SET v_tick = v_tick + 1;
        END IF;
    END WHILE;

    INSERT INTO zz_conc (tag, sid, step, ok, msg)
    VALUES (p_tag, p_self, 'wait', IF(v_n > 0, 1, 0),
            IF(v_n > 0, CONCAT('已等到 ', p_wait_sid, '/', p_wait_step),
                       CONCAT('未等到 ', p_wait_sid, '/', p_wait_step)))
    ON DUPLICATE KEY UPDATE ok = VALUES(ok), msg = VALUES(msg), ts = NOW(3);
END$$

-- 执行一条查询并把观测值登记到 msg，用于"失败后没有留下记录"这类断言
CREATE PROCEDURE hg_value(IN p_tag VARCHAR(40), IN p_sid VARCHAR(8),
                          IN p_step VARCHAR(20), IN p_expr TEXT)
BEGIN
    DECLARE v_err INT DEFAULT 0;
    DECLARE v_msg VARCHAR(300) DEFAULT '';

    DECLARE CONTINUE HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_msg = MESSAGE_TEXT;
        SET v_err = 1;
    END;

    SET @hg_sql = CONCAT(
        'INSERT INTO zz_conc (tag, sid, step, ok, msg) VALUES (',
        QUOTE(p_tag), ', ', QUOTE(p_sid), ', ', QUOTE(p_step), ', 1, LEFT(IFNULL(',
        p_expr, ', ''NULL''), 290)) ON DUPLICATE KEY UPDATE ok = 1, msg = VALUES(msg), ts = NOW(3)');
    PREPARE hg_st FROM @hg_sql;
    EXECUTE hg_st;
    DEALLOCATE PREPARE hg_st;

    IF v_err = 1 THEN
        INSERT INTO zz_conc (tag, sid, step, ok, msg)
        VALUES (p_tag, p_sid, p_step, 0, LEFT(v_msg, 290))
        ON DUPLICATE KEY UPDATE ok = 0, msg = VALUES(msg), ts = NOW(3);
    END IF;
END$$

-- 登记一条过程性观测：用于记录"已加锁""已释放"这类不是语句成败的事实
CREATE PROCEDURE hg_note(IN p_tag VARCHAR(40), IN p_sid VARCHAR(8),
                         IN p_step VARCHAR(20), IN p_msg VARCHAR(300))
BEGIN
    INSERT INTO zz_conc (tag, sid, step, ok, msg)
    VALUES (p_tag, p_sid, p_step, 1, LEFT(IFNULL(p_msg, ''), 290))
    ON DUPLICATE KEY UPDATE ok = VALUES(ok), msg = VALUES(msg), ts = NOW(3);
END$$

DELIMITER ;
