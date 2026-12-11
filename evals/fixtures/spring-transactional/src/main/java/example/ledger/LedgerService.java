package example.ledger;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class LedgerService {
    private final JdbcTemplate database;

    public LedgerService(JdbcTemplate database) {
        this.database = database;
    }

    public void post(int id) {
        this.persist(id);
    }

    @Transactional
    public void persist(int id) {
        database.update("insert into ledger (id) values (?)", id);
        database.update("insert into receipts (id) values (?)", id);
    }
}
