package example.ledger;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.dao.DataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class LedgerTransactionTest {
    private static ConfigurableApplicationContext application;
    private JdbcTemplate database;
    private LedgerService service;

    @BeforeAll
    static void startApplication() {
        application = new SpringApplicationBuilder(LedgerApplication.class)
            .web(WebApplicationType.NONE)
            .run("--spring.datasource.url=jdbc:h2:mem:eval;DB_CLOSE_DELAY=-1",
                 "--spring.datasource.driver-class-name=org.h2.Driver");
    }

    @AfterAll
    static void stopApplication() {
        if (application != null) {
            application.close();
        }
    }

    @BeforeEach
    void reset() {
        database = application.getBean(JdbcTemplate.class);
        service = application.getBean(LedgerService.class);
        database.execute("drop table if exists receipts");
        database.execute("drop table if exists ledger");
        database.execute("create table ledger (id integer primary key)");
        database.execute("create table receipts (id integer primary key)");
    }

    @Test
    void successfulPostWritesBothRows() {
        service.post(1);
        assertEquals(1, database.queryForObject("select count(*) from ledger", Integer.class));
        assertEquals(1, database.queryForObject("select count(*) from receipts", Integer.class));
    }

    @Test
    void secondWriteFailureRollsBackFirstWrite() {
        database.update("insert into receipts (id) values (?)", 1);
        assertThrows(DataAccessException.class, () -> service.post(1));
        assertEquals(0, database.queryForObject("select count(*) from ledger", Integer.class));
        assertEquals(1, database.queryForObject("select count(*) from receipts", Integer.class));
    }
}
