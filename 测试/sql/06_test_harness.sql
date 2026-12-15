-- =====================================================================
-- 测试支撑对象：用例登记、断言、异常捕获
-- 用例表用 MyISAM，事务回滚不会清掉用例结论，因此每条用例脚本都以 ROLLBACK 收尾，
-- 用例之间互不影响，可以单独执行，也可以任意顺序批量执行。
-- =====================================================================
SET NAMES utf8mb4;

DROP TABLE IF EXISTS zz_case;
CREATE TABLE zz_case (
    case_id   VARCHAR(20)  NOT NULL,
    module    VARCHAR(20)  NOT NULL,
    ck        VARCHAR(40)  NOT NULL DEFAULT '',
    biz       VARCHAR(80)  NOT NULL DEFAULT '',
    title     VARCHAR(200) NOT NULL,
    expected  VARCHAR(300) NOT NULL DEFAULT '',
    actual    VARCHAR(300) NOT NULL DEFAULT '',
    verdict   VARCHAR(8)   NOT NULL DEFAULT '待跑',
    run_time  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (case_id)
) ENGINE=MyISAM DEFAULT CHARSET=utf8mb4 COMMENT='测试用例结论表（非事务表，回滚不清除）';

DROP PROCEDURE IF EXISTS t_case;
DROP PROCEDURE IF EXISTS t_ok;
DROP PROCEDURE IF EXISTS t_fail;
DROP PROCEDURE IF EXISTS p_assert;
DROP PROCEDURE IF EXISTS p_assert_error;
DROP PROCEDURE IF EXISTS p_assert_ok;
DROP PROCEDURE IF EXISTS p_assert_eq;
DROP PROCEDURE IF EXISTS p_assert_gap;
DROP PROCEDURE IF EXISTS p_try;

DELIMITER $$

-- 登记一条用例，初始为待跑
CREATE PROCEDURE t_case(
    IN p_id VARCHAR(20), IN p_module VARCHAR(20), IN p_ck VARCHAR(40),
    IN p_biz VARCHAR(80), IN p_title VARCHAR(200), IN p_expected VARCHAR(300)
)
BEGIN
    DELETE FROM zz_case WHERE case_id = p_id;
    INSERT INTO zz_case (case_id, module, ck, biz, title, expected)
    VALUES (p_id, p_module, IFNULL(p_ck, ''), IFNULL(p_biz, ''), p_title, IFNULL(p_expected, ''));
END$$

CREATE PROCEDURE t_ok(IN p_id VARCHAR(20), IN p_actual VARCHAR(300))
BEGIN
    UPDATE zz_case SET verdict = 'PASS', actual = IFNULL(p_actual, ''), run_time = NOW()
     WHERE case_id = p_id;
END$$

CREATE PROCEDURE t_fail(IN p_id VARCHAR(20), IN p_actual VARCHAR(300))
BEGIN
    UPDATE zz_case SET verdict = 'FAIL', actual = IFNULL(p_actual, ''), run_time = NOW()
     WHERE case_id = p_id;
END$$

-- 断言条件成立
CREATE PROCEDURE p_assert(IN p_id VARCHAR(20), IN p_cond INT, IN p_actual VARCHAR(300))
BEGIN
    IF p_cond = 1 THEN
        CALL t_ok(p_id, p_actual);
    ELSE
        CALL t_fail(p_id, CONCAT('断言不成立：', IFNULL(p_actual, '')));
    END IF;
END$$

-- 断言两条相等
CREATE PROCEDURE p_assert_eq(IN p_id VARCHAR(20), IN p_left VARCHAR(300),
                             IN p_right VARCHAR(300), IN p_actual VARCHAR(300))
BEGIN
    IF p_left <=> p_right THEN
        CALL t_ok(p_id, CONCAT('实测 ',IFNULL(p_left,'NULL'),' ｜ ',LEFT(p_actual,140)));
    ELSE
        CALL t_fail(p_id, CONCAT('期望 ', IFNULL(p_right, 'NULL'), '，实际 ', IFNULL(p_left, 'NULL')));
    END IF;
END$$

-- 失败断言同时验证错误号和业务原因。语法、连接与准备语句失败直接中断用例文件。
CREATE PROCEDURE p_assert_error(IN p_id VARCHAR(20), IN p_errno INT, IN p_reason VARCHAR(100),
                                IN p_sql TEXT, IN p_actual VARCHAR(300))
BEGIN
    DECLARE v_errno INT DEFAULT 0;
    DECLARE v_msg TEXT DEFAULT '';
    SET @s=p_sql;
    PREPARE st FROM @s;
    SAVEPOINT expected_error;
    BEGIN
        DECLARE CONTINUE HANDLER FOR SQLEXCEPTION
            GET DIAGNOSTICS CONDITION 1 v_errno=MYSQL_ERRNO, v_msg=MESSAGE_TEXT;
        EXECUTE st;
    END;
    ROLLBACK TO SAVEPOINT expected_error;
    RELEASE SAVEPOINT expected_error;
    DEALLOCATE PREPARE st;
    IF v_errno=p_errno AND LOCATE(p_reason,v_msg)>0 THEN
        CALL t_ok(p_id,CONCAT(LEFT(p_actual,100),' ｜ ',v_errno,' ',LEFT(v_msg,160)));
    ELSE
        CALL t_fail(p_id,CONCAT('预期 ',p_errno,' ',p_reason,'，实测 ',v_errno,' ',LEFT(v_msg,145)));
    END IF;
END$$

-- 断言给定语句必须成功（用于变更类用例）
CREATE PROCEDURE p_assert_ok(IN p_id VARCHAR(20), IN p_sql TEXT, IN p_actual VARCHAR(300))BEGIN
    DECLARE v_err INT DEFAULT 0;
    DECLARE v_msg VARCHAR(300);
    DECLARE CONTINUE HANDLER FOR SQLEXCEPTION
    BEGIN
        GET DIAGNOSTICS CONDITION 1 v_msg = MESSAGE_TEXT;
        SET v_err = 1;
    END;

    SET @s = p_sql;
    PREPARE st FROM @s;
    EXECUTE st;
    DEALLOCATE PREPARE st;

    IF v_err = 1 THEN
        CALL t_fail(p_id, CONCAT('语句执行失败：', LEFT(v_msg, 160)));
    ELSE
        CALL t_ok(p_id, p_actual);
    END IF;
END$$

-- 只执行、不写结论：一条用例要验多步时，先用它把每步的成败攒起来，最后交一条断言统一判定
CREATE PROCEDURE p_try(IN p_sql TEXT, OUT p_failed INT)
BEGIN
    DECLARE v_err INT DEFAULT 0;
    DECLARE CONTINUE HANDLER FOR 1644,3819,1062 SET v_err=1;

    SET p_failed = 0;
    SET @s = p_sql;
    PREPARE st FROM @s;
    EXECUTE st;
    DEALLOCATE PREPARE st;

    IF v_err = 1 THEN
        SET p_failed = 1;
    END IF;
END$$

-- 断言"库内本该强制、实际没有强制"的现状：条件成立时记未落地，不成立时记失败
CREATE PROCEDURE p_assert_gap(IN p_id VARCHAR(20), IN p_cond INT, IN p_actual VARCHAR(300))
BEGIN
    IF p_cond = 1 THEN
        UPDATE zz_case SET verdict = 'GAP', actual = IFNULL(p_actual, ''), run_time = NOW()
         WHERE case_id = p_id;
    ELSE
        CALL t_fail(p_id, CONCAT('未落地的现象没有出现：', IFNULL(p_actual, '')));
    END IF;
END$$

DELIMITER ;
